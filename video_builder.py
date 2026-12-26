"""Build Yaadein Shorts (9:16) and Long-Form (16:9) MP4 videos: Pure Hindi audio + English subtitles."""

import asyncio
import math
import os
import random
import shutil
import subprocess
from pathlib import Path
from typing import Iterable

import edge_tts
import requests

from logo_generator import create_end_screen_card, create_intro_card, generate_channel_logo
from motion_visuals import auto_build_visual_spec, render_motion_clip

ASSETS_DIR = Path(__file__).parent / "assets"
MUSIC_DIR = ASSETS_DIR / "music"
LOCAL_CLIPS_DIR = ASSETS_DIR / "clips"


def _find_binary(name: str) -> str:
    """Locate ffmpeg/ffprobe on PATH or in WinGet install directories."""
    found = shutil.which(name)
    if found:
        return found
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        links = Path(local_app) / "Microsoft" / "WinGet" / "Links" / f"{name}.exe"
        if links.exists():
            return str(links)
        pkg_root = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
        if pkg_root.exists():
            matches = list(pkg_root.glob(f"Gyan.FFmpeg*/**/{name}.exe"))
            if matches:
                return str(matches[0])
    raise FileNotFoundError(f"Could not find {name}.exe. Install Gyan.FFmpeg via winget.")


FFMPEG_BIN = _find_binary("ffmpeg")
FFPROBE_BIN = _find_binary("ffprobe")

# Crisp, engaging English narrator pool for EduZonr (English only, no subtitles, energetic pace)
ENGLISH_VOICE_POOL = [
    ("en-US-AvaNeural", "+8%", "+1Hz"),
    ("en-US-AndrewNeural", "+7%", "+0Hz"),
]
HINDI_VOICE_POOL = ENGLISH_VOICE_POOL  # backwards-compat alias

# Cinematic color language by pillar: Aviation=Blue, Mysteries=Dark Cyan, Psychology=Purple, Myths=Gold
CATEGORY_STYLE_MAP = {
    "aviation": {
        "name": "aviation_blue",
        "grade": "eq=contrast=1.06:saturation=0.92:brightness=-0.02,colorbalance=rs=-0.04:gs=0.00:bs=0.06,vignette=angle=PI/5",
        "caption_color": "&H00FFFFFF",
        "outline_color": "&H00381D0A",
    },
    "india mysteries": {
        "name": "mystery_cyan",
        "grade": "eq=contrast=1.05:saturation=0.88:brightness=-0.02,colorbalance=rs=-0.04:gs=0.03:bs=0.04,vignette=angle=PI/4",
        "caption_color": "&H00FFF8E8",
        "outline_color": "&H0026220B",
    },
    "psychology": {
        "name": "psychology_purple",
        "grade": "eq=contrast=1.06:saturation=0.86:brightness=-0.03,colorbalance=rs=0.03:gs=-0.02:bs=0.05,vignette=angle=PI/4",
        "caption_color": "&H00FFFFFF",
        "outline_color": "&H0033122A",
    },
    "myth vs reality": {
        "name": "myth_gold",
        "grade": "eq=contrast=1.07:saturation=0.90:brightness=-0.01,colorbalance=rs=0.06:gs=0.03:bs=-0.05,vignette=angle=PI/5",
        "caption_color": "&H00FFFFFF",
        "outline_color": "&H00122436",
    },
}

HIGHLIGHT_WORDS = {
    "rotate", "vr", "occ", "dgca", "icao", "faa", "isro", "nasa", "rbi",
    "ballast", "bleed", "earworm", "saraswati", "mystery", "truth", "safety",
    "turbulence", "stepwells", "chand", "baori", "arthritis", "yaadein",
}

# Rotate visual aesthetics so every upload looks fresh
STYLE_PRESETS = [
    {
        "name": "warm_90s",
        "grade": "eq=contrast=1.06:saturation=0.90:brightness=-0.02,colorbalance=rs=0.05:gs=0.02:bs=-0.04,vignette=angle=PI/5",
        "caption_color": "&H00FFFFFF",
        "outline_color": "&H0014284B",
    },
    {
        "name": "monsoon_cool",
        "grade": "eq=contrast=1.04:saturation=0.84:brightness=-0.03,colorbalance=rs=-0.03:gs=0.01:bs=0.05,vignette=angle=PI/4",
        "caption_color": "&H00E8F8FF",
        "outline_color": "&H00201810",
    },
    {
        "name": "classic_sepia",
        "grade": "eq=contrast=1.08:saturation=0.76:brightness=-0.01,colorbalance=rs=0.06:gs=0.03:bs=-0.05,vignette=angle=PI/5",
        "caption_color": "&H00D7F5FF",
        "outline_color": "&H00101010",
    },
    {
        "name": "evening_amber",
        "grade": "eq=contrast=1.05:saturation=0.95:brightness=-0.02,colorbalance=rs=0.06:gs=0.00:bs=-0.05,vignette=angle=PI/6",
        "caption_color": "&H00FFFFFF",
        "outline_color": "&H00000000",
    },
]


def _format_ass_time(seconds: float) -> str:
    """Convert seconds to ASS subtitle timestamp format H:MM:SS.cs."""
    total_cs = max(0, int(round(seconds * 100)))
    cs = total_cs % 100
    total_s = total_cs // 100
    s = total_s % 60
    m = (total_s // 60) % 60
    h = total_s // 3600
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _probe_duration(media_path: Path) -> float:
    """Return media duration in seconds using ffprobe."""
    cmd = [
        FFPROBE_BIN,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return float(result.stdout.strip())


async def _synthesize_line_with_fallback(
    text: str,
    raw_mp3: Path,
    voice: str,
    rate: str,
    pitch: str,
    prefer_gtts: bool = False,
) -> tuple[str, bool]:
    """Synthesize a single line using edge-tts with retries & voice fallback, then gTTS backup.

    Returns (engine_label, edge_tts_blocked_hint).
    """
    last_exc: Exception | None = None
    if not prefer_gtts:
        fallback_voices = [voice]
        for candidate in ("en-US-AndrewNeural", "en-US-AvaNeural", "en-US-AriaNeural", "en-US-GuyNeural"):
            if candidate not in fallback_voices:
                fallback_voices.append(candidate)

        for v_idx, v in enumerate(fallback_voices):
            max_attempts = 2 if v_idx == 0 else 1
            for attempt in range(1, max_attempts + 1):
                try:
                    raw_mp3.unlink(missing_ok=True)
                    communicate = edge_tts.Communicate(text=text, voice=v, rate=rate, pitch=pitch)
                    await communicate.save(str(raw_mp3))
                    if raw_mp3.exists() and raw_mp3.stat().st_size > 200:
                        return f"edge-tts:{v}", False
                    raise RuntimeError(f"edge-tts produced empty file for voice {v}")
                except Exception as exc:
                    last_exc = exc
                    wait_s = min(6.0, (1.5 ** attempt) + random.uniform(0.3, 0.9))
                    print(
                        f"[TTS] edge-tts failed (voice={v}, attempt={attempt}/{max_attempts}): "
                        f"{type(exc).__name__}: {exc}. Retrying in {wait_s:.1f}s..."
                    )
                    await asyncio.sleep(wait_s)

    # Final safety net: gTTS (free Google TTS, immune to Edge WebSocket 1006 / Azure IP blocks)
    try:
        from gtts import gTTS

        gtts_raw = raw_mp3.with_suffix(".gtts.mp3")
        gtts_raw.unlink(missing_ok=True)
        if not prefer_gtts:
            print(f"[TTS] All edge-tts voices failed ({last_exc}); switching to gTTS.")
        tts = gTTS(text=text, lang="en", tld="com", slow=False)
        tts.save(str(gtts_raw))
        subprocess.run(
            [
                FFMPEG_BIN,
                "-y",
                "-i",
                str(gtts_raw),
                "-af",
                "atempo=1.10",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                str(raw_mp3),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        gtts_raw.unlink(missing_ok=True)
        if raw_mp3.exists() and raw_mp3.stat().st_size > 200:
            return "gtts:en", True
    except Exception as gtts_exc:
        raise RuntimeError(
            f"All TTS engines failed. Last edge-tts error: {last_exc}; gTTS error: {gtts_exc}"
        ) from gtts_exc

    raise RuntimeError(f"All TTS engines failed to generate audio. Last error: {last_exc}")


async def _synthesize_hindi_lines(
    lines_hi: list[str],
    voice: str,
    rate: str,
    pitch: str,
    work_dir: Path,
) -> list[tuple[Path, float]]:
    """Synthesize each sentence, trim leading/trailing dead-air silence, and return exact trimmed durations."""
    results: list[tuple[Path, float]] = []
    edge_blocked = False
    for idx, line in enumerate(lines_hi):
        raw_mp3 = work_dir / f"tts_raw_{idx}.mp3"
        trimmed_mp3 = work_dir / f"tts_{idx}.mp3"
        engine_used, edge_blocked = await _synthesize_line_with_fallback(
            text=line.strip(),
            raw_mp3=raw_mp3,
            voice=voice,
            rate=rate,
            pitch=pitch,
            prefer_gtts=edge_blocked,
        )
        print(f"[TTS] Line {idx + 1}/{len(lines_hi)} synthesized via {engine_used}")
        # Small pause between requests to avoid triggering Edge TTS rate limits
        if idx + 1 < len(lines_hi) and not edge_blocked:
            await asyncio.sleep(0.35)
        # Strip awkward TTS leading/trailing pauses so narration flows seamlessly!
        cmd_trim = [
            FFMPEG_BIN,
            "-y",
            "-i",
            str(raw_mp3),
            "-af",
            "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,"
            "areverse,"
            "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.05,"
            "areverse",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(trimmed_mp3),
        ]
        subprocess.run(cmd_trim, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        part_use = trimmed_mp3 if (trimmed_mp3.exists() and _probe_duration(trimmed_mp3) > 0.25) else raw_mp3
        results.append((part_use, _probe_duration(part_use)))
    return results


def _concat_audio_parts(parts: list[Path], out_mp3: Path, work_dir: Path) -> float:
    """Normalize per-line TTS audio to 48kHz stereo with micro-fades, then concatenate cleanly."""
    clean_parts: list[Path] = []
    for idx, p in enumerate(parts):
        clean_wav = work_dir / f"tts_clean_{idx}.wav"
        dur = max(0.05, _probe_duration(p))
        fade_out_st = max(0.0, dur - 0.025)
        cmd_norm = [
            FFMPEG_BIN,
            "-y",
            "-i",
            str(p),
            "-af",
            f"aresample=48000,aformat=sample_fmts=s16:channel_layouts=stereo,afade=t=in:st=0:d=0.015,afade=t=out:st={fade_out_st:.3f}:d=0.025",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(clean_wav),
        ]
        subprocess.run(cmd_norm, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        clean_parts.append(clean_wav)

    concat_file = work_dir / "audio_concat.txt"
    concat_file.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in clean_parts),
        encoding="utf-8",
    )
    cmd = [
        FFMPEG_BIN,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_file),
        "-ar",
        "48000",
        "-ac",
        "2",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "192k",
        str(out_mp3),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return _probe_duration(out_mp3)


def _highlight_keywords(phrase: str, base_color: str) -> str:
    """Highlight numbers and key documentary terms in gold/yellow inside ASS captions."""
    out_words: list[str] = []
    for raw in phrase.split():
        clean = raw.strip(".,!?;:'\"()-—").lower()
        if clean in HIGHLIGHT_WORDS or any(ch.isdigit() for ch in clean):
            out_words.append(f"{{\\c&H0000D7FF&}}{raw}{{\\c{base_color}}}")
        else:
            out_words.append(raw)
    return " ".join(out_words)


def _write_synced_english_ass(
    lines_en: list[str],
    durations: list[float],
    ass_path: Path,
    width: int,
    height: int,
    style_preset: dict,
) -> None:
    """Write crisp English ASS subtitles with yellow keyword highlights synced to Hindi audio."""
    font_size = 58 if width < height else 46
    margin_v = int(height * 0.17) if width < height else int(height * 0.09)
    primary = style_preset["caption_color"]
    outline = style_preset["outline_color"]

    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {width}\n"
        f"PlayResY: {height}\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,Arial,{font_size},{primary},&H0000D7FF,{outline},&H64000000,"
        f"-1,0,0,0,100,100,0,0,1,4,2,2,60,60,{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )

    dialogues: list[str] = []
    cursor = 0.0
    for en_line, line_dur in zip(lines_en, durations):
        words = en_line.strip().split()
        if not words:
            cursor += line_dur
            continue

        chunk_size = 5
        chunks = [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size)]
        total_words = len(words)
        sub_cursor = cursor

        for chunk in chunks:
            chunk_words = len(chunk.split())
            chunk_dur = line_dur * (chunk_words / total_words)
            start_t = sub_cursor
            end_t = sub_cursor + chunk_dur
            styled = _highlight_keywords(chunk, primary)
            dialogues.append(
                f"Dialogue: 0,{_format_ass_time(start_t)},{_format_ass_time(end_t)},Default,,0,0,0,,{styled}"
            )
            sub_cursor = end_t

        cursor += line_dur

    # Add a sleek documentary header bar (ASS layer 1) showing series & key fact/stat callouts
    header_dialogues: list[str] = []
    if style_preset.get("series_label"):
        badge_text = style_preset["series_label"]
        badge_y = 90 if width < height else 46
        badge_fs = 34 if width < height else 28
        header_dialogues.append(
            f"Dialogue: 1,0:00:00.00,{_format_ass_time(cursor)},Default,,0,0,0,,"
            f"{{\\an8\\pos({width // 2},{badge_y})\\fs{badge_fs}\\b1\\c&H0000D7FF&\\3c&H00101824&\\bord4\\shad2}}{badge_text}"
        )

    ass_path.write_text(header + "\n".join(header_dialogues + dialogues) + "\n", encoding="utf-8")


def _download_pixabay_clips(
    queries: Iterable[str],
    api_key: str,
    work_dir: Path,
    target_count: int = 0,
    orientation: str = "portrait",
) -> list[Path]:
    """Download unique HD royalty-free stock clips from Pixabay API — ideally one per sentence."""
    if not api_key or api_key == "your_pixabay_api_key_here":
        return []

    query_list = [q.strip() for q in queries if q and q.strip()]
    if not query_list:
        return []

    needed = max(len(query_list), target_count)
    clips: list[Path] = []
    used_hit_ids: set[int] = set()
    query_cache: dict[str, list[dict]] = {}

    for idx in range(needed):
        query = query_list[idx % len(query_list)]
        if query not in query_cache:
            try:
                resp = requests.get(
                    "https://pixabay.com/api/videos/",
                    params={"key": api_key, "q": query, "per_page": 20},
                    timeout=20,
                )
                query_cache[query] = resp.json().get("hits", []) if resp.status_code == 200 else []
            except Exception:
                query_cache[query] = []

        hits = [h for h in query_cache[query] if h.get("id") not in used_hit_ids]
        if not hits:
            # Fallback: pick any unused hit across already-fetched queries
            for fallback_hits in query_cache.values():
                unused = [h for h in fallback_hits if h.get("id") not in used_hit_ids]
                if unused:
                    hits = unused
                    break
        if not hits:
            continue

        # Prefer clips matching target orientation (portrait for Shorts, landscape for Long-Form)
        def _matches_orientation(hit: dict) -> bool:
            v = hit.get("videos", {})
            sample = v.get("large") or v.get("medium") or v.get("small") or {}
            w, h = sample.get("width", 0), sample.get("height", 0)
            if not w or not h:
                return False
            return (h >= w) if orientation == "portrait" else (w >= h)

        orient_hits = [h for h in hits if _matches_orientation(h)]
        picked = orient_hits[0] if orient_hits else hits[0]
        hit_id = picked.get("id")
        if hit_id is not None:
            used_hit_ids.add(hit_id)

        videos = picked.get("videos", {})
        # Prefer HD (medium ~1280px or large ~1920px) for sharp high-res picture without huge bloat
        chosen = videos.get("large") or videos.get("medium") or videos.get("small")
        if not chosen or not chosen.get("url"):
            continue
        clip_path = work_dir / f"pixabay_{idx}.mp4"
        try:
            video_data = requests.get(chosen["url"], timeout=45)
            if video_data.status_code == 200 and len(video_data.content) > 50_000:
                clip_path.write_bytes(video_data.content)
                clips.append(clip_path)
        except Exception:
            continue
    return clips


def _download_pexels_clips(
    queries: Iterable[str],
    api_key: str,
    orientation: str,
    work_dir: Path,
) -> list[Path]:
    """Download royalty-free stock clips from Pexels API."""
    if not api_key:
        return []

    clips: list[Path] = []
    headers = {"Authorization": api_key}
    for idx, query in enumerate(queries):
        resp = requests.get(
            "https://api.pexels.com/videos/search",
            headers=headers,
            params={"query": query, "orientation": orientation, "per_page": 5},
            timeout=20,
        )
        if resp.status_code != 200:
            continue
        videos = resp.json().get("videos", [])
        if not videos:
            continue
        picked = random.choice(videos)
        files = sorted(
            picked.get("video_files", []),
            key=lambda f: f.get("width", 0),
            reverse=True,
        )
        hd = next((f for f in files if f.get("width", 0) <= 1920), files[0] if files else None)
        if not hd or not hd.get("link"):
            continue
        clip_path = work_dir / f"clip_{idx}.mp4"
        video_data = requests.get(hd["link"], timeout=40)
        if video_data.status_code == 200:
            clip_path.write_bytes(video_data.content)
            clips.append(clip_path)
    return clips


def _pick_local_clips() -> list[Path]:
    """Return local MP4/MOV clips from assets/clips if available."""
    if not LOCAL_CLIPS_DIR.exists():
        return []
    clips: list[Path] = []
    for ext in ("*.mp4", "*.mov", "*.mkv"):
        clips.extend(sorted(LOCAL_CLIPS_DIR.glob(ext)))
    return clips


CATEGORY_MUSIC_MAP = {
    "aviation": ["02_aviation_discovery.mp3", "03_aviation_mystery.mp3"],
    "aviation facts": ["02_aviation_discovery.mp3"],
    "aviation secrets": ["03_aviation_mystery.mp3"],
    "india mysteries": ["04_india_mysteries.mp3"],
    "india facts": ["04_india_mysteries.mp3"],
    "hidden history": ["05_hidden_history.mp3"],
    "psychology": ["06_psychology.mp3"],
    "human behavior": ["06_psychology.mp3"],
    "myth vs reality": ["07_myth_vs_reality.mp3"],
    "storytelling": ["08_human_stories.mp3"],
    "real-life story": ["08_human_stories.mp3"],
    "nostalgia": ["08_human_stories.mp3"],
    "space": ["09_space_science.mp3"],
    "science": ["09_space_science.mp3"],
    "hidden science": ["09_space_science.mp3"],
    "technology": ["09_space_science.mp3"],
}


def _pick_background_music(category: str = "") -> Path | None:
    """Pick the matching instrumental track for the category, avoiding intro/outro files."""
    if not MUSIC_DIR.exists():
        return None
    cat_key = category.strip().lower()
    candidates = CATEGORY_MUSIC_MAP.get(cat_key, [])
    existing = [MUSIC_DIR / name for name in candidates if (MUSIC_DIR / name).exists()]
    if existing:
        return random.choice(existing)

    # Fallback: any loopable track except 01_yaadein_intro and 10_yaadein_outro
    tracks: list[Path] = []
    for ext in ("*.mp3", "*.wav", "*.m4a"):
        for p in MUSIC_DIR.glob(ext):
            if not p.name.startswith(("01_", "10_")):
                tracks.append(p)
    return random.choice(tracks) if tracks else None


def _image_to_clip(
    image_path: Path,
    duration: float,
    width: int,
    height: int,
    out_mp4: Path,
) -> None:
    """Convert a static PNG card into a smooth 30fps MP4 segment."""
    cmd = [
        FFMPEG_BIN,
        "-y",
        "-loop",
        "1",
        "-i",
        str(image_path),
        "-t",
        f"{duration:.2f}",
        "-vf",
        f"scale={width}:{height},setsar=1",
        "-r",
        "30",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _build_visual_track(
    clips: list[Path],
    duration: float,
    width: int,
    height: int,
    visual_out: Path,
    work_dir: Path,
    style_preset: dict,
    clip_durations: list[float] | None = None,
    visual_specs: list[dict | None] | None = None,
    category: str = "",
    topic: dict | None = None,
    spoken_lines: list[str] | None = None,
    series_label: str = "EduZonr",
    animation_only: bool = True,
) -> None:
    """Create a 100% animated, colorful VFX presentation visual track (no random stock clips)."""
    base_filter = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1,"
        f"{style_preset['grade']}"
    )

    norm_clips: list[Path] = []
    xfade_dur = 0.28
    if clip_durations:
        total_segs = len(clip_durations)
        seg_durs_actual: list[float] = []
        for idx, seg_dur in enumerate(clip_durations):
            # Add xfade overlap to every clip except the last so total length matches narration exactly
            pad = xfade_dur if idx < total_segs - 1 else 0.0
            seg_d = max(1.5, float(seg_dur) + pad)
            norm = work_dir / f"seg_{idx}.mp4"
            spec = visual_specs[idx] if (visual_specs and idx < len(visual_specs)) else None
            if not (isinstance(spec, dict) and spec.get("type")):
                if animation_only:
                    line_txt = spoken_lines[idx] if (spoken_lines and idx < len(spoken_lines)) else ""
                    spec = auto_build_visual_spec(line_txt, idx, total_segs, topic or {"category": category})
            if isinstance(spec, dict) and spec.get("type"):
                rendered = render_motion_clip(
                    spec=spec,
                    duration=seg_d,
                    width=width,
                    height=height,
                    out_mp4=norm,
                    ffmpeg_bin=FFMPEG_BIN,
                    category=category,
                    series_label=series_label,
                )
                if rendered is not None:
                    norm_clips.append(rendered)
                    seg_durs_actual.append(_probe_duration(rendered))
                    continue
                line_txt = spoken_lines[idx] if (spoken_lines and idx < len(spoken_lines)) else ""
                fallback_spec = {"type": "hero" if idx == 0 else "flow", "badge": category.upper() or "EDUZONR", "title": " ".join(line_txt.split()[:5]) or "Key Concept", "subtitle": line_txt[:80], "steps": [" ".join(line_txt.split()[k:k+3]) for k in range(0, min(len(line_txt.split()), 12), 3)][:4] or ["Observe", "Analyze", "Connect", "Master"]}
                rendered = render_motion_clip(
                    spec=fallback_spec,
                    duration=seg_d,
                    width=width,
                    height=height,
                    out_mp4=norm,
                    ffmpeg_bin=FFMPEG_BIN,
                    category=category,
                    series_label=series_label,
                )
                if rendered is not None:
                    norm_clips.append(rendered)
                    seg_durs_actual.append(_probe_duration(rendered))
                    continue

            if not clips:
                fallback_spec = {"type": "stat", "badge": category or "EDUZONR", "value": idx + 1, "label": "Key Concept", "fill": 0.85}
                rendered = render_motion_clip(fallback_spec, seg_d, width, height, norm, FFMPEG_BIN, category=category, series_label=series_label)
                if rendered is not None:
                    norm_clips.append(rendered)
                    seg_durs_actual.append(_probe_duration(rendered))
                    continue

            clip = clips[idx % len(clips)]
            seg_filter = f"{base_filter},unsharp=3:3:0.4:3:3:0.0"
            cmd = [
                FFMPEG_BIN,
                "-y",
                "-stream_loop",
                "-1",
                "-i",
                str(clip),
                "-t",
                f"{seg_d:.2f}",
                "-an",
                "-vf",
                seg_filter,
                "-r",
                "30",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                str(norm),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            norm_clips.append(norm)
            seg_durs_actual.append(_probe_duration(norm))
    else:
        seg_durs_actual = []
        fallback_spec = auto_build_visual_spec((topic or {}).get("title", "EduZonr"), 0, 1, topic or {"category": category})
        norm = work_dir / "seg_0.mp4"
        rendered = render_motion_clip(fallback_spec, max(2.0, duration), width, height, norm, FFMPEG_BIN, category=category, series_label=series_label)
        if rendered is not None:
            norm_clips.append(rendered)
            seg_durs_actual.append(_probe_duration(rendered))

    # Join clips with seamless FFmpeg xfade transitions (ZERO black flashes or hard cuts!)
    if len(norm_clips) >= 2 and len(norm_clips) == len(seg_durs_actual):
        transitions = ("smoothleft", "wipeleft", "circleopen", "slideleft", "smoothup")
        inputs: list[str] = []
        for nc in norm_clips:
            inputs.extend(["-i", str(nc)])
        filter_parts: list[str] = []
        prev_label = "0:v"
        offset = max(0.2, seg_durs_actual[0] - xfade_dur)
        for i in range(1, len(norm_clips)):
            out_label = f"v{i}"
            tr = transitions[(i - 1) % len(transitions)]
            filter_parts.append(
                f"[{prev_label}][{i}:v]xfade=transition={tr}:duration={xfade_dur:.2f}:offset={offset:.3f}[{out_label}]"
            )
            prev_label = out_label
            offset += max(0.2, seg_durs_actual[i] - xfade_dur)
        cmd = [
            FFMPEG_BIN,
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            f"[{prev_label}]",
            "-t",
            f"{duration:.2f}",
            "-r",
            "30",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            str(visual_out),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return

    concat_file = work_dir / "concat.txt"
    concat_file.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in norm_clips),
        encoding="utf-8",
    )
    cmd = [
        FFMPEG_BIN,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_file),
        "-t",
        f"{duration:.2f}",
        "-c",
        "copy",
        str(visual_out),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def build_video(
    topic: dict,
    output_path: Path,
    work_dir: Path,
    mode: str = "short",
    include_sonic_intro: bool = False,
) -> Path:
    """Render a complete EduZonr MP4 video: ENGLISH ONLY, NO SUBTITLES, 100% animated VFX presentation."""
    work_dir.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    is_short = mode == "short"
    width, height = (1080, 1920) if is_short else (1920, 1080)

    # ENGLISH ONLY: always narrate lines_en (fall back to lines_hi only if lines_en absent)
    lines_en = topic.get("lines_en") or topic.get("lines") or topic.get("lines_hi", [])

    default_voice, default_rate, default_pitch = ENGLISH_VOICE_POOL[
        topic.get("_voice_index", random.randrange(len(ENGLISH_VOICE_POOL))) % len(ENGLISH_VOICE_POOL)
    ]
    voice = topic.get("voice") or default_voice
    rate = topic.get("rate") or default_rate
    pitch = topic.get("pitch") or default_pitch
    format_mode = (topic.get("format_mode") or "").strip().lower()
    cat_key = topic.get("category", "").strip().lower()
    format_grade_map = {
        "scale_mystery": {
            "name": "eduzonr_cosmic",
            "grade": "eq=contrast=1.08:saturation=1.10:brightness=0.00",
            "caption_color": "&H00FFFFFF",
            "outline_color": "&H00381442",
        },
        "analogy_explainer": {
            "name": "eduzonr_science_3d",
            "grade": "eq=contrast=1.06:saturation=1.08:brightness=0.00",
            "caption_color": "&H00FFFFFF",
            "outline_color": "&H00321B0A",
        },
        "exam_sprint": {
            "name": "eduzonr_blueprint",
            "grade": "eq=contrast=1.06:saturation=1.05:brightness=0.00",
            "caption_color": "&H00FFFFFF",
            "outline_color": "&H001E280A",
        },
    }
    style_preset = dict(
        format_grade_map.get(format_mode)
        or CATEGORY_STYLE_MAP.get(cat_key)
        or random.choice(STYLE_PRESETS)
    )
    series_label = topic.get("series", "EduZonr")
    style_preset["series_label"] = series_label

    voice_mp3 = work_dir / "voice.mp3"
    visual_mp4 = work_dir / "visual.mp4"

    part_results = asyncio.run(
        _synthesize_hindi_lines(lines_en, voice, rate, pitch, work_dir)
    )
    part_paths = [item[0] for item in part_results]
    part_durations = [item[1] for item in part_results]

    duration = _concat_audio_parts(part_paths, voice_mp3, work_dir)

    total_duration = duration + (6.0 if not is_short else 0.6)

    # 100% animated colorful VFX educational presentations — NO random stock footage!
    visual_specs = topic.get("visuals") or []
    category_key = format_mode or topic.get("category", "") or "science"
    if is_short:
        short_seg_durs = list(part_durations)
        if short_seg_durs:
            short_seg_durs[-1] += 0.6
        _build_visual_track(
            [],
            total_duration,
            width,
            height,
            visual_mp4,
            work_dir,
            style_preset,
            clip_durations=short_seg_durs if short_seg_durs else None,
            visual_specs=visual_specs if visual_specs else None,
            category=category_key,
            topic=topic,
            spoken_lines=lines_en,
            series_label=series_label,
            animation_only=True,
        )
    else:
        generate_channel_logo()
        intro_count = 2 if len(part_durations) >= 2 else 1
        intro_dur = max(4.5, sum(part_durations[:intro_count]))
        end_dur = 10.0
        body_durs = part_durations[intro_count:] if len(part_durations) > intro_count else part_durations
        body_lines = lines_en[intro_count:] if len(lines_en) > intro_count else lines_en
        body_specs = visual_specs[intro_count:] if (visual_specs and len(visual_specs) > intro_count) else visual_specs
        body_dur = max(total_duration - intro_dur - end_dur, sum(body_durs), 5.0)

        intro_png = work_dir / "intro_card.png"
        end_png = work_dir / "end_card.png"
        intro_mp4 = work_dir / "intro.mp4"
        body_mp4 = work_dir / "body.mp4"
        end_mp4 = work_dir / "end.mp4"

        create_intro_card(
            series=topic.get("series", "EduZonr Concept Mastery"),
            episode_label=topic.get("episode", "Episode 1"),
            title=topic.get("title", "EduZonr"),
            out_path=intro_png,
        )
        create_end_screen_card(
            next_episode=topic.get("next_episode", "Next Episode Coming Soon"),
            out_path=end_png,
            sources=topic.get("sources"),
        )
        _image_to_clip(intro_png, intro_dur, width, height, intro_mp4)
        _build_visual_track(
            [],
            body_dur,
            width,
            height,
            body_mp4,
            work_dir,
            style_preset,
            clip_durations=body_durs if body_durs else None,
            visual_specs=body_specs if body_specs else None,
            category=category_key,
            topic=topic,
            spoken_lines=body_lines,
            series_label=series_label,
            animation_only=True,
        )
        _image_to_clip(end_png, end_dur, width, height, end_mp4)

        full_concat = work_dir / "full_long_concat.txt"
        full_concat.write_text(
            "\n".join(
                f"file '{p.resolve().as_posix()}'"
                for p in (intro_mp4, body_mp4, end_mp4)
            ),
            encoding="utf-8",
        )
        subprocess.run(
            [
                FFMPEG_BIN,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(full_concat),
                "-c",
                "copy",
                str(visual_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    music_path = _pick_background_music(topic.get("category", ""))
    intro_audio = MUSIC_DIR / "01_yaadein_intro.mp3"
    outro_audio = MUSIC_DIR / "10_yaadein_outro.mp3"
    sfx_dir = ASSETS_DIR / "sfx"
    luts_dir = ASSETS_DIR / "luts"

    # Optional .cube LUT color grading (assets/luts/<name>.cube)
    lut_filter = ""
    lut_name = (topic.get("lut") or "").strip()
    if lut_name:
        lut_path = luts_dir / lut_name
        if lut_path.exists():
            lut_esc = lut_path.resolve().as_posix().replace(":", r"\:")
            lut_filter = f"lut3d='{lut_esc}',"

    # Build SFX cue list (0s hook bass_drop, scene whooshes, chime on stat/rule/compare/takeaway cards)
    sfx_cues: list[tuple[Path, int, float]] = []
    if (sfx_dir / "bass_drop.wav").exists():
        sfx_cues.append((sfx_dir / "bass_drop.wav", 0, 0.22))
    if part_durations:
        cursor_ms = 0
        for idx, pd in enumerate(part_durations):
            if idx > 0 and idx < 10 and (sfx_dir / "whoosh.wav").exists():
                sfx_cues.append((sfx_dir / "whoosh.wav", max(0, cursor_ms - 80), 0.16))
            spec = visual_specs[idx] if (visual_specs and idx < len(visual_specs)) else None
            if isinstance(spec, dict) and spec.get("type") in ("stat", "rule", "compare", "takeaway", "hero") and (sfx_dir / "chime.wav").exists():
                sfx_cues.append((sfx_dir / "chime.wav", cursor_ms + 100, 0.18))
            cursor_ms += int(round(pd * 1000))

    use_sonic_intro = (not is_short or include_sonic_intro) and intro_audio.exists()
    use_outro = (not is_short) and outro_audio.exists()

    # NO SUBTITLES: clean, vibrant VFX presentation video filter only!
    fade_out_start = max(0.0, total_duration - 0.5)
    video_vf = f"{lut_filter}fade=t=in:st=0:d=0.30,fade=t=out:st={fade_out_start:.2f}:d=0.50"

    if music_path:
        inputs = ["-i", str(visual_mp4), "-i", str(voice_mp3), "-stream_loop", "-1", "-i", str(music_path)]
        audio_labels = ["[nar]", "[bg]"]
        filter_parts = [
            f"[0:v]{video_vf}[v]",
            "[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,highpass=f=80,acompressor=threshold=-18dB:ratio=2.5:attack=15:release=150,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[nar]",
            "[2:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,lowpass=f=3500,volume=0.09[bg]",
        ]
        next_idx = 3

        for sfx_i, (sfx_path, delay_ms, vol) in enumerate(sfx_cues):
            inputs.extend(["-i", str(sfx_path)])
            lbl = f"sfx{sfx_i}"
            filter_parts.append(f"[{next_idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,adelay={delay_ms}|{delay_ms},volume={vol:.2f}[{lbl}]")
            audio_labels.append(f"[{lbl}]")
            next_idx += 1

        if use_sonic_intro:
            inputs.extend(["-i", str(intro_audio)])
            filter_parts.append(f"[{next_idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume=0.32[intro_a]")
            audio_labels.append("[intro_a]")
            next_idx += 1

        if use_outro:
            outro_delay_ms = max(0, int((total_duration - 10.5) * 1000))
            inputs.extend(["-i", str(outro_audio)])
            filter_parts.append(f"[{next_idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,adelay={outro_delay_ms}|{outro_delay_ms},volume=0.32[outro_a]")
            audio_labels.append("[outro_a]")

        mix_inputs = "".join(audio_labels)
        filter_parts.append(f"{mix_inputs}amix=inputs={len(audio_labels)}:duration=first:dropout_transition=2:normalize=0,alimiter=limit=0.95[a]")
        cmd = [
            FFMPEG_BIN,
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-t",
            f"{total_duration:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "19",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    else:
        cmd = [
            FFMPEG_BIN,
            "-y",
            "-i",
            str(visual_mp4),
            "-i",
            str(voice_mp3),
            "-vf",
            video_vf,
            "-af",
            "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,highpass=f=80,acompressor=threshold=-18dB:ratio=2.5:attack=15:release=150,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,alimiter=limit=0.95",
            "-t",
            f"{total_duration:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "19",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(output_path),
        ]

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return output_path
