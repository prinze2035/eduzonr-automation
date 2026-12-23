"""Automatic high-CTR, 3-element YouTube thumbnail generator (1280x720 JPG) for YADEEIN."""

import os
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from video_builder import FFMPEG_BIN

BASE_DIR = Path(__file__).parent
ASSETS_DIR = BASE_DIR / "assets"
LOGO_PATH = ASSETS_DIR / "yaadein_logo.png"

CATEGORY_ACCENTS = {
    "aviation": (56, 189, 248),      # Electric cyan
    "india mysteries": (255, 209, 102),  # Warm gold
    "hidden history": (255, 209, 102),
    "psychology": (192, 132, 252),   # Vivid purple
    "myth vs reality": (251, 146, 60),   # Bright amber-orange
    "science": (52, 211, 153),       # Emerald
    "space": (96, 165, 250),         # Cosmic blue
    "technology": (34, 211, 238),    # Tech cyan
    "storytelling": (244, 114, 182), # Cinema rose-gold
}


def _find_bold_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Locate a bold sans-serif font on Windows or Linux (GitHub Actions runner)."""
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\seguisb.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _extract_frame(video_path: Path, frame_path: Path, timestamp: str = "00:00:08") -> bool:
    """Extract a crisp background frame from the rendered video."""
    cmd = [
        FFMPEG_BIN,
        "-y",
        "-ss",
        timestamp,
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(frame_path),
    ]
    try:
        subprocess.run(
            cmd,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return frame_path.exists() and frame_path.stat().st_size > 10_000
    except Exception:
        return False


def _short_hook_text(topic: dict) -> str:
    """Return a punchy 3–4 word uppercase English hook for the thumbnail."""
    if topic.get("thumbnail_text"):
        return str(topic["thumbnail_text"]).strip().upper()

    # Derive a crisp curiosity hook from the English first line or series/episode
    series = topic.get("series", "YADEEIN").upper()
    if "AVIATION" in series:
        return "SECRET BEHIND\nEVERY FLIGHT"
    if "UNTOLD INDIA" in series:
        return "HIDDEN TRUTH\nOF INDIA"
    if "COSMIC" in series or "SPACE" in series:
        return "WHAT REALLY\nHAPPENS?"
    if "CINEMA" in series:
        return "HOW MOVIES\nHACK YOU"
    if "MONEY" in series:
        return "THE HIDDEN\nMONEY TRICK"

    first_en = (topic.get("lines_en") or [""])[0]
    words = [w for w in re.findall(r"[A-Za-z0-9%]+", first_en) if len(w) > 2]
    if len(words) >= 4:
        return " ".join(words[:2]).upper() + "\n" + " ".join(words[2:4]).upper()
    return "THE REAL\nTRUTH!"


def generate_thumbnail(topic: dict, video_path: Path, out_jpg: Path) -> Path:
    """Generate a high-contrast 1280x720 JPG thumbnail (<2 MB) matching the video topic."""
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    frame_tmp = out_jpg.parent / f"{out_jpg.stem}_frame.jpg"

    W, H = 1280, 720
    has_frame = _extract_frame(video_path, frame_tmp, "00:00:10")
    if not has_frame:
        has_frame = _extract_frame(video_path, frame_tmp, "00:00:02")

    if has_frame:
        bg = Image.open(frame_tmp).convert("RGB")
        # Crop/fit cleanly to 16:9 1280x720
        bg_ratio = bg.width / bg.height
        target_ratio = W / H
        if bg_ratio > target_ratio:
            new_w = int(bg.height * target_ratio)
            left = (bg.width - new_w) // 2
            bg = bg.crop((left, 0, left + new_w, bg.height))
        else:
            new_h = int(bg.width / target_ratio)
            top = (bg.height - new_h) // 2
            bg = bg.crop((0, top, bg.width, top + new_h))
        bg = bg.resize((W, H), Image.Resampling.LANCZOS)
        bg = ImageEnhance.Contrast(bg).enhance(1.22)
        bg = ImageEnhance.Color(bg).enhance(1.18)
        bg = ImageEnhance.Sharpness(bg).enhance(1.25)
    else:
        bg = Image.new("RGB", (W, H), (11, 19, 43))

    # Left-side dark gradient scrim for ultra-crisp text legibility on mobile
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for x in range(W):
        alpha = int(215 * max(0.0, 1.0 - (x / (W * 0.82))))
        od.line([(x, 0), (x, H)], fill=(8, 14, 32, alpha))

    cat_key = topic.get("category", "").strip().lower()
    accent = CATEGORY_ACCENTS.get(cat_key, (255, 209, 102))

    # Sleek left vertical accent stripe + outer cinematic frame line
    od.rectangle([(0, 0), (14, H)], fill=(*accent, 255))
    composed = Image.alpha_composite(bg.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(composed)

    # Top pill: Series badge (small, crisp)
    pill_text = topic.get("series", "YADEEIN").upper()[:26]
    pill_font = _find_bold_font(30)
    pb = draw.textbbox((0, 0), pill_text, font=pill_font)
    pw, ph = pb[2] - pb[0], pb[3] - pb[1]
    px, py = 58, 66
    draw.rounded_rectangle([(px, py), (px + pw + 38, py + ph + 20)], radius=10, fill=(*accent, 255))
    draw.text((px + 19, py + 7), pill_text, font=pill_font, fill=(11, 19, 43, 255))

    # Main 3–4 word bold hook text with thick black outline (mobile-first readability)
    hook_text = _short_hook_text(topic)
    hook_font = _find_bold_font(112)
    lines = hook_text.split("\n")[:2]
    y_cursor = 210
    for idx, line in enumerate(lines):
        color = (255, 255, 255, 255) if idx == 0 else (*accent, 255)
        draw.text(
            (58, y_cursor),
            line,
            font=hook_font,
            fill=color,
            stroke_width=10,
            stroke_fill=(6, 10, 20, 255),
        )
        y_cursor += 132

    # Subtle bottom-right YADEEIN circular brand badge
    if LOGO_PATH.exists():
        try:
            logo = Image.open(LOGO_PATH).convert("RGBA").resize((104, 104), Image.Resampling.LANCZOS)
            mask = Image.new("L", (104, 104), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, 104, 104), fill=255)
            composed.paste(logo, (W - 140, H - 138), mask)
        except Exception:
            pass

    final = composed.convert("RGB")
    final.save(out_jpg, format="JPEG", quality=92, optimize=True)

    # Clean temp frame
    frame_tmp.unlink(missing_ok=True)
    return out_jpg
