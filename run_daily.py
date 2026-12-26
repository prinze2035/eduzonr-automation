"""Daily & weekly orchestrator for Yaadein YouTube automation."""

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from seo_helper import build_seo_metadata
from thumbnail_generator import generate_thumbnail
from video_builder import build_video
from youtube_uploader import set_thumbnail, upload_video

BASE_DIR = Path(__file__).parent
STATE_FILE = BASE_DIR / "state.json"
OUTPUT_DIR = BASE_DIR / "output"
WORK_DIR = BASE_DIR / "work"
LOGS_DIR = BASE_DIR / "logs"
LOCK_FILE = BASE_DIR / "run.lock"
LOCK_STALE_SECONDS = 3600  # 1 hour
LOCK_WAIT_SECONDS = 1800   # Wait up to 30 min if another run is active


def _setup_logging() -> logging.Logger:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "yaadein.log"
    logger = logging.getLogger("yaadein")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    # Under pythonw.exe sys.stdout is None
    if sys.stdout is not None:
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(sh)

    return logger


def _acquire_lock(logger: logging.Logger) -> None:
    """Acquire an exclusive lock file so simultaneous catch-up tasks queue instead of colliding."""
    deadline = time.time() + LOCK_WAIT_SECONDS
    while True:
        try:
            fd = os.open(str(LOCK_FILE), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(f"{os.getpid()} {datetime.now().isoformat()}\n")
            return
        except FileExistsError:
            try:
                age = time.time() - LOCK_FILE.stat().st_mtime
                if age > LOCK_STALE_SECONDS:
                    logger.warning("Removing stale lock file (age=%.0fs).", age)
                    LOCK_FILE.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue

            if time.time() >= deadline:
                raise TimeoutError("Timed out waiting for another Yaadein run to finish (run.lock held).")
            logger.info("Another Yaadein task is running; waiting 15s...")
            time.sleep(15)


def _release_lock() -> None:
    LOCK_FILE.unlink(missing_ok=True)


def _load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"used_ids": []}


def _save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _format_chapters(topic: dict, total_lines: int) -> str:
    """Build clickable YouTube chapter timestamps for Long-Form videos (00:00 required first)."""
    lines_en = topic.get("lines_en") or []
    lines_hi = topic.get("lines_hi") or []
    count = max(total_lines, len(lines_en), len(lines_hi), 1)
    # Estimate ~14s per spoken documentary sentence (refined later if chapters metadata present)
    chapters: list[str] = []
    if topic.get("chapters"):
        for ch in topic["chapters"]:
            chapters.append(f"{ch}")
    else:
        for idx, line in enumerate(lines_en):
            if idx == 0 or "chapter" in line.lower() or (len(lines_en) >= 8 and idx in (2, 4, 6, 8, count - 1)):
                secs = idx * 14
                mm, ss = divmod(secs, 60)
                label = line.split(".")[0].strip()
                label = label[:72].rstrip(" ,;:-")
                if idx == 0:
                    mm, ss = 0, 0
                if label:
                    chapters.append(f"{mm:02d}:{ss:02d} - {label}")
    if len(chapters) < 3:
        return ""
    return "In this video, you'll learn:\n" + "\n".join(chapters)


def _find_related_long(topic: dict, state: dict) -> dict | None:
    """Pick the best matching uploaded Long-Form video for a Short to drive watch hours."""
    longs = state.get("uploaded_long_videos") or []
    if not longs:
        return None
    cat = topic.get("category", "").strip().lower()
    for entry in reversed(longs):
        if entry.get("category", "").strip().lower() == cat:
            return entry
    return longs[-1]


def _build_rich_description(topic: dict, mode: str, hashtag_line: str, related_long: dict | None = None) -> str:
    """Generate a compliant, high-retention educational description for EduZonr."""
    parts: list[str] = []
    if mode == "short" and related_long and related_long.get("id"):
        parts.append(
            f"Watch the full weekly revision & memory tricks on EduZonr:\n"
            f"{related_long.get('title', 'Full Revision')} — https://youtu.be/{related_long['id']}"
        )

    base_desc = topic.get("description", "").strip()
    if base_desc:
        parts.append(base_desc)

    if mode == "long":
        chapter_block = _format_chapters(topic, len(topic.get("lines_hi") or []))
        if chapter_block and "00:00" not in base_desc:
            parts.append(chapter_block)
        parts.append(
            "Have a doubt on any concept or numerical? Drop your question in the comments — "
            "we reply in English (or reply 'Hindi' for Hinglish explanation)!\n"
            "Subscribe to EduZonr for daily Class 9 & 10 concept Shorts and weekly memory-trick revisions."
        )
    else:
        parts.append(
            "Have a doubt? Comment your question below (English or Hindi) — and subscribe to EduZonr for daily concept Shorts!"
        )

    sources = topic.get("sources") or []
    if sources and "Sources" not in base_desc:
        parts.append(f"References: {', '.join(sources)}")

    parts.append(
        "Disclaimer: EduZonr is an independent educational channel and is not affiliated with, sponsored by, or endorsed by any education board, government body, or textbook publisher. "
        "All explanations, examples, and animations are 100% original and created strictly for concept learning.\n"
        "Visuals & Audio: Licensed royalty-free stock footage (Pixabay/Pexels), original procedural animations & SFX, and AI-assisted narration (disclosed per YouTube synthetic-media policy)."
    )
    parts.append(hashtag_line)
    return "\n\n".join(parts)


def _build_studio_education_details(topic: dict, mode: str, video_duration_s: float | None = None) -> dict[str, str]:
    """Build copy-paste values for YouTube Studio's Education-only fields.

    Note: YouTube Data API v3 supports categoryId='27' (Education) but does not expose
    Studio's Type, Problems, Academic system, or Level fields via API.
    """
    fmt = (topic.get("format_mode") or "").strip().lower()
    edu_type = "Problem walkthrough" if (fmt == "exam_sprint" or "solve" in topic.get("title", "").lower()) else "Concept overview"
    if mode == "long" and "revision" in topic.get("title", "").lower():
        edu_type = "Lecture"

    max_ts = max(1, int(video_duration_s) - 2) if (video_duration_s and video_duration_s > 3) else (24 if mode == "short" else 180)
    lines_en = topic.get("lines_en") or []
    problems: list[str] = []
    if topic.get("problems"):
        problems = [str(p).strip() for p in topic["problems"] if str(p).strip()]
    else:
        clean_title = topic.get("title", "").split("|")[0].replace("#shorts", "").strip()
        if clean_title:
            problems.append(f"0:00 {clean_title}")
        total_lines = max(len(lines_en), 1)
        for idx, line in enumerate(lines_en):
            if idx > 0 and "?" in line and len(problems) < 5:
                if video_duration_s and video_duration_s > 3:
                    secs = min(max_ts, max(1, int(round((idx / total_lines) * (video_duration_s - 2)))))
                else:
                    secs = min(max_ts, idx * (5 if mode == "short" else 14))
                mm, ss = divmod(secs, 60)
                problems.append(f"{mm}:{ss:02d} {line.strip()}")

    raw_lvl = (topic.get("class_level") or "Class 10").strip().lower()
    if "10" in raw_lvl:
        studio_level = "Class 10"
    elif "9" in raw_lvl:
        studio_level = "Class 9"
    else:
        studio_level = "Class 10"
    return {
        "type": edu_type,
        "problems": "\n".join(problems),
        "academic_system": "India",
        "level": studio_level,
    }


def _check_upload_cooldown(mode: str, state: dict, logger: logging.Logger) -> None:
    """Anti-spam guard: prevent burst uploads from simultaneous wake-up catch-ups."""
    key = f"last_upload_{mode}"
    last_iso = state.get(key)
    if not last_iso:
        return
    min_hours = 4.0 if mode == "short" else 20.0
    try:
        elapsed_hours = (datetime.now() - datetime.fromisoformat(last_iso)).total_seconds() / 3600.0
    except ValueError:
        return
    if elapsed_hours < min_hours:
        logger.warning(
            "Anti-spam cooldown active for mode=%s (last upload %.1fh ago < %.1fh min). Skipping this run cleanly.",
            mode,
            elapsed_hours,
            min_hours,
        )
        sys.exit(0)


def _pick_next_topic(mode: str, state: dict) -> dict:
    topics_file = BASE_DIR / ("topics_shorts.json" if mode == "short" else "topics_long.json")
    topics = json.loads(topics_file.read_text(encoding="utf-8"))
    used = set(state.get("used_ids", []))
    for topic in topics:
        if topic["id"] not in used:
            return topic
    raise RuntimeError(f"All topics in {topics_file.name} have been used. Add more topics to continue.")


def main() -> None:
    load_dotenv(BASE_DIR / ".env")
    logger = _setup_logging()

    parser = argparse.ArgumentParser(description="Yaadein YouTube Video Automation")
    parser.add_argument("--mode", choices=["short", "long"], default="short", help="short (9:16) or long (16:9)")
    parser.add_argument("--upload", action="store_true", help="Upload rendered video to YouTube via Data API v3")
    parser.add_argument("--reuse-rendered", action="store_true", help="Reuse latest rendered MP4 for the next topic if present")
    parser.add_argument("--force", action="store_true", help="Bypass anti-spam cooldown guard for manual testing")
    args = parser.parse_args()

    logger.info("=== Starting Yaadein run (mode=%s, upload=%s) ===", args.mode, args.upload)
    _acquire_lock(logger)
    try:
        state = _load_state()
        if args.upload and not args.force:
            _check_upload_cooldown(args.mode, state, logger)
        topic = _pick_next_topic(args.mode, state)

        short_count = state.get("short_count", 0)
        total_runs = len(state.get("used_ids", []))
        topic["_voice_index"] = total_runs
        include_sonic_intro = args.mode == "long" or (args.mode == "short" and (short_count + 1) % 5 == 0)

        out_file = None
        if args.reuse_rendered:
            existing = sorted(OUTPUT_DIR.glob(f"{topic['id']}_*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
            if existing:
                out_file = existing[0]
                logger.info("Reusing existing rendered video: %s", out_file)

        if out_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_file = OUTPUT_DIR / f"{topic['id']}_{timestamp}.mp4"
            job_work_dir = WORK_DIR / f"{topic['id']}_{timestamp}"
            logger.info("[%s] Building video for: %s (sonic_intro=%s)", args.mode.upper(), topic["title"], include_sonic_intro)
            build_video(
                topic=topic,
                output_path=out_file,
                work_dir=job_work_dir,
                mode=args.mode,
                include_sonic_intro=include_sonic_intro,
            )
            logger.info("Rendered video saved at: %s", out_file)

        if args.upload:
            hashtag_line, seo_tags = build_seo_metadata(topic, mode=args.mode)
            related_long = _find_related_long(topic, state) if args.mode == "short" else None
            full_description = _build_rich_description(topic, args.mode, hashtag_line, related_long=related_long)
            video_id = upload_video(
                video_path=out_file,
                title=topic["title"],
                description=full_description,
                tags=seo_tags,
            )
            logger.info("Uploaded video ID: %s", video_id)
            edit_url = f"https://studio.youtube.com/video/{video_id}/edit"
            logger.info("Direct publish link (Private -> Public): %s", edit_url)
            if args.mode == "long":
                state.setdefault("uploaded_long_videos", []).append(
                    {
                        "id": video_id,
                        "topic_id": topic["id"],
                        "category": topic.get("category", ""),
                        "title": topic["title"],
                    }
                )
            vid_dur = None
            try:
                from video_builder import _probe_duration
                vid_dur = _probe_duration(out_file)
            except Exception:
                vid_dur = None
            edu_details = _build_studio_education_details(topic, args.mode, video_duration_s=vid_dur)
            state.setdefault("pending_studio_sync", []).append(
                {
                    "video_id": video_id,
                    "topic_id": topic["id"],
                    "title": topic["title"],
                    "channel": "EduZonr",
                    "type": edu_details["type"],
                    "academic_system": edu_details["academic_system"],
                    "level": edu_details["level"],
                    "problems": edu_details["problems"],
                    "keep_private": True,
                    "synced": False,
                }
            )
            logger.info(
                "Studio Education Details (manual paste — not exposed by Data API v3):\n"
                "  Type: %s\n  Academic system: %s\n  Level: %s\n  Problems:\n%s",
                edu_details["type"],
                edu_details["academic_system"],
                edu_details["level"],
                edu_details["problems"],
            )
            summary_path = os.getenv("GITHUB_STEP_SUMMARY")
            if summary_path:
                with open(summary_path, "a", encoding="utf-8") as sf:
                    sf.write(f"### Video Uploaded Successfully!\n")
                    sf.write(f"- **Title:** {topic['title']}\n")
                    sf.write(f"- **Hashtags:** `{hashtag_line}`\n")
                    sf.write(f"- **Direct Publish Link (Private → Public):** {edit_url}\n")
                    if related_long and related_long.get("id"):
                        sf.write(
                            f"- **Suggested Related Video to pin in Studio:** "
                            f"{related_long.get('title', '')} (`https://youtu.be/{related_long['id']}`)\n"
                        )
                    sf.write("\n#### YouTube Studio Education Fields (copy-paste — API doesn't expose these)\n")
                    sf.write(f"- **Category:** `Education` (already set via API `categoryId=27`)\n")
                    sf.write(f"- **Type:** `{edu_details['type']}`\n")
                    sf.write(f"- **Academic system:** `{edu_details['academic_system']}`\n")
                    sf.write(f"- **Level:** `{edu_details['level']}`\n")
                    sf.write(f"- **Problems:**\n```text\n{edu_details['problems']}\n```\n")

            # Auto-generate and attach a high-CTR 1280x720 thumbnail for Long-Form videos
            if args.mode == "long":
                thumb_path = OUTPUT_DIR / f"{topic['id']}_thumb.jpg"
                try:
                    generate_thumbnail(topic, out_file, thumb_path)
                    set_thumbnail(video_id, thumb_path)
                except Exception as exc:
                    logger.warning("Thumbnail generation/upload skipped: %s", exc)

            state[f"last_upload_{args.mode}"] = datetime.now().isoformat()

        state.setdefault("used_ids", []).append(topic["id"])
        if args.mode == "short":
            state["short_count"] = short_count + 1
        _save_state(state)
        logger.info("=== Done (%s) ===", topic["id"])
    except Exception:
        logger.exception("Yaadein run FAILED")
        sys.exit(1)
    finally:
        _release_lock()


if __name__ == "__main__":
    main()
