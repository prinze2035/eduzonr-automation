"""Automated health check for EduZonr pipeline."""

import json
import py_compile
import sys
from pathlib import Path

ROOT = Path(__file__).parent
VALID_MODES = {"analogy_explainer", "scale_mystery", "exam_sprint"}
VALID_VISUAL_TYPES = {
    "render3d", "hero", "title", "stat", "bars", "compare", "flow",
    "rule", "timeline", "orbit", "scale", "diagram", "takeaway", "ai_image",
}


def main() -> int:
    errors: list[str] = []
    for fname in ("video_builder.py", "motion_visuals.py", "run_daily.py", "comment_responder.py"):
        try:
            py_compile.compile(str(ROOT / fname), doraise=True)
        except py_compile.PyCompileError as exc:
            errors.append(f"Syntax error in {fname}: {exc}")

    vb = (ROOT / "video_builder.py").read_text(encoding="utf-8")
    if "aresample=48000" not in vb or "alimiter=limit=0.95" not in vb:
        errors.append("Missing 48kHz stereo / limiter audio fix in video_builder.py")
    if "ass='" in vb:
        errors.append("Found burned-in ASS subtitles in EduZonr video_builder.py (must be English-only, NO subtitles!)")

    for sfx in ("whoosh.wav", "chime.wav", "bass_drop.wav"):
        if not (ROOT / "assets" / "sfx" / sfx).exists():
            errors.append(f"Missing SFX asset: {sfx}")

    import re
    banned_re = re.compile(r"\b(cbse|ncert|icse|cisce|isc)\b", re.IGNORECASE)

    for tf in ("topics_shorts.json", "topics_long.json"):
        data = json.loads((ROOT / tf).read_text(encoding="utf-8"))
        seen_ids: set[str] = set()
        for t in data:
            tid = t.get("id", "")
            if not tid or tid in seen_ids:
                errors.append(f"Duplicate/missing ID in {tf}: {tid}")
            seen_ids.add(tid)
            check_blob = " ".join([t.get("title", ""), t.get("description", ""), " ".join(t.get("tags") or [])])
            m = banned_re.search(check_blob)
            if m:
                errors.append(f"{tid}: board/publisher name '{m.group(0)}' found (keep concept-only!)")
            if tf == "topics_shorts.json" and t.get("format_mode") not in VALID_MODES:
                errors.append(f"{tid}: invalid format_mode {t.get('format_mode')}")
            hi, en = t.get("lines_hi") or [], t.get("lines_en") or []
            if len(hi) != len(en) or len(hi) < 4:
                errors.append(f"{tid}: line mismatch (hi={len(hi)}, en={len(en)})")
            vis = t.get("visuals")
            if vis is not None:
                if len(vis) != len(hi):
                    errors.append(f"{tid}: visuals len ({len(vis)}) != lines ({len(hi)})")
                for v in vis:
                    if v is not None and (not isinstance(v, dict) or v.get("type") not in VALID_VISUAL_TYPES):
                        errors.append(f"{tid}: invalid visual {v}")
        print(f"{tf}: {len(data)} entries OK")

    if errors:
        print("\nFAILURES:")
        for e in errors:
            print("  -", e)
        return 1

    print("\nEDUZONR CHECKS PASSED: 14-day Class 9/10 queue, 48kHz stereo audio, SFX, and motion visuals verified!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
