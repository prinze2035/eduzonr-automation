"""Generate catchy Yaadein channel logo (1024x1024), long-form Intro Card (1920x1080), and End Screen Card (1920x1080)."""

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ASSETS_DIR = Path(__file__).parent / "assets"
LOGO_PATH = ASSETS_DIR / "yaadein_logo.png"
BANNER_PATH = ASSETS_DIR / "yaadein_banner.png"

# Colors: Midnight Navy, Warm Gold, Crisp White, Crimson Subscribe Accent
BG_DARK = (10, 18, 38)
BG_MID = (18, 34, 68)
GOLD = (245, 185, 66)
GOLD_SOFT = (212, 148, 42)
WHITE = (248, 250, 252)
MUTED = (185, 198, 220)
CRIMSON = (220, 38, 38)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load clean Windows Segoe UI / Arial font with graceful fallback."""
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _draw_radial_bg(width: int, height: int) -> Image.Image:
    """Create a rich midnight-navy radial gradient background."""
    img = Image.new("RGB", (width, height), BG_DARK)
    draw = ImageDraw.Draw(img)
    cx, cy = width // 2, height // 2
    max_r = int(math.hypot(cx, cy))
    steps = 45
    for i in range(steps, 0, -1):
        t = 1.0 - (i / steps)
        r = int(BG_DARK[0] + (BG_MID[0] - BG_DARK[0]) * (t ** 1.4))
        g = int(BG_DARK[1] + (BG_MID[1] - BG_DARK[1]) * (t ** 1.4))
        b = int(BG_DARK[2] + (BG_MID[2] - BG_DARK[2]) * (t ** 1.4))
        rad = int(max_r * (i / steps))
        draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(r, g, b))
    return img


def _draw_emblem(draw: ImageDraw.ImageDraw, cx: int, cy: int, radius: int) -> None:
    """Draw a catchy compass-spark-aperture emblem representing Curiosity, Aviation & Stories."""
    # Outer gold rings
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], outline=GOLD, width=max(4, radius // 22))
    inner_r = int(radius * 0.84)
    draw.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r], outline=GOLD_SOFT, width=max(2, radius // 40))

    # 4-point compass/curiosity star
    outer_pts = []
    for k in range(8):
        angle = math.radians(k * 45 - 90)
        dist = radius * (0.68 if k % 2 == 0 else 0.22)
        outer_pts.append((cx + math.cos(angle) * dist, cy + math.sin(angle) * dist))
    draw.polygon(outer_pts, fill=GOLD)

    # Inner dark core + bright spark dot
    core_r = int(radius * 0.14)
    draw.ellipse([cx - core_r, cy - core_r, cx + core_r, cy + core_r], fill=BG_DARK, outline=WHITE, width=max(2, radius // 45))


def generate_channel_logo(out_path: Path = LOGO_PATH) -> Path:
    """Generate 1024x1024 Yaadein YouTube channel logo."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    size = 1024
    img = _draw_radial_bg(size, size)
    draw = ImageDraw.Draw(img)

    # Emblem in upper-center
    _draw_emblem(draw, size // 2, 355, 195)

    # Brand Name: YADEEIN
    font_brand = _load_font(128, bold=True)
    brand_text = "YADEEIN"
    bbox = draw.textbbox((0, 0), brand_text, font=font_brand)
    bw = bbox[2] - bbox[0]
    draw.text(((size - bw) // 2, 600), brand_text, font=font_brand, fill=WHITE)

    # Gold accent bar
    draw.rounded_rectangle([312, 755, 712, 763], radius=4, fill=GOLD)

    # Tagline
    font_tag = _load_font(34, bold=True)
    tag_text = "STORIES  •  FACTS  •  MYSTERIES  •  TRUTHS"
    tbbox = draw.textbbox((0, 0), tag_text, font=font_tag)
    tw = tbbox[2] - tbbox[0]
    draw.text(((size - tw) // 2, 795), tag_text, font=font_tag, fill=GOLD)

    img.save(out_path, "PNG")
    return out_path


def _wrap_text(text: str, font: ImageFont.ImageFont, max_width: int, draw: ImageDraw.ImageDraw) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        test = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def create_intro_card(series: str, episode_label: str, title: str, out_path: Path) -> Path:
    """Create 1920x1080 long-form series opening card."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 1920, 1080
    img = _draw_radial_bg(w, h)
    draw = ImageDraw.Draw(img)

    # Emblem + Brand at top
    _draw_emblem(draw, w // 2, 230, 110)

    font_brand = _load_font(78, bold=True)
    brand = "YADEEIN"
    bb = draw.textbbox((0, 0), brand, font=font_brand)
    draw.text(((w - (bb[2] - bb[0])) // 2, 370), brand, font=font_brand, fill=WHITE)

    font_tag = _load_font(28, bold=True)
    tag = "STORIES  •  FACTS  •  MYSTERIES  •  TRUTHS"
    tb = draw.textbbox((0, 0), tag, font=font_tag)
    draw.text(((w - (tb[2] - tb[0])) // 2, 465), tag, font=font_tag, fill=GOLD)

    # Series pill
    font_series = _load_font(34, bold=True)
    series_text = f"{series.upper()}   |   {episode_label.upper()}"
    sb = draw.textbbox((0, 0), series_text, font=font_series)
    sw = sb[2] - sb[0]
    pad_x = 46
    draw.rounded_rectangle(
        [(w - sw) // 2 - pad_x, 545, (w + sw) // 2 + pad_x, 615],
        radius=35,
        fill=(26, 48, 92),
        outline=GOLD,
        width=3,
    )
    draw.text(((w - sw) // 2, 558), series_text, font=font_series, fill=GOLD)

    # Episode Title
    font_title = _load_font(56, bold=True)
    wrapped = _wrap_text(title, font_title, 1500, draw)
    y = 670
    for line in wrapped[:3]:
        lb = draw.textbbox((0, 0), line, font=font_title)
        draw.text(((w - (lb[2] - lb[0])) // 2, y), line, font=font_title, fill=WHITE)
        y += 74

    img.save(out_path, "PNG")
    return out_path


def create_end_screen_card(next_episode: str, out_path: Path, sources: list[str] | None = None) -> Path:
    """Create 1920x1080 Netflix-style Coming Next & Sources end-screen card."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 1920, 1080
    img = _draw_radial_bg(w, h)
    draw = ImageDraw.Draw(img)

    font_thanks = _load_font(56, bold=True)
    thanks = "COMING NEXT ON YADEEIN"
    tb = draw.textbbox((0, 0), thanks, font=font_thanks)
    draw.text(((w - (tb[2] - tb[0])) // 2, 90), thanks, font=font_thanks, fill=GOLD)

    font_sub = _load_font(28, bold=True)
    sub = "STORIES  •  FACTS  •  MYSTERIES  •  TRUTHS"
    sb = draw.textbbox((0, 0), sub, font=font_sub)
    draw.text(((w - (sb[2] - sb[0])) // 2, 168), sub, font=font_sub, fill=MUTED)

    _draw_emblem(draw, 460, 470, 130)
    draw.rounded_rectangle([210, 650, 710, 735], radius=42, fill=CRIMSON)
    font_cta = _load_font(32, bold=True)
    cta = "SUBSCRIBE FOR NEXT EPISODE"
    cb = draw.textbbox((0, 0), cta, font=font_cta)
    draw.text((210 + (500 - (cb[2] - cb[0])) // 2, 673), cta, font=font_cta, fill=WHITE)

    draw.rounded_rectangle([840, 310, 1740, 750], radius=28, fill=(20, 36, 72), outline=GOLD, width=3)
    font_next_lbl = _load_font(30, bold=True)
    draw.text((900, 355), "UP NEXT IN THIS SERIES:", font=font_next_lbl, fill=GOLD)

    font_next = _load_font(46, bold=True)
    wrapped = _wrap_text(next_episode, font_next, 780, draw)
    y = 425
    for line in wrapped[:3]:
        draw.text((900, y), line, font=font_next, fill=WHITE)
        y += 64

    font_hint = _load_font(26, bold=False)
    draw.text((900, 675), "Subscribe so you don't miss what we reveal next!", font=font_hint, fill=MUTED)

    src_text = "Sources: " + " • ".join(sources) if sources else "Verified Public & Institutional Sources"
    font_src = _load_font(26, bold=True)
    sb2 = draw.textbbox((0, 0), src_text, font=font_src)
    draw.text(((w - (sb2[2] - sb2[0])) // 2, 855), src_text, font=font_src, fill=MUTED)

    font_footer = _load_font(30, bold=True)
    footer = "What do you think the answer is? Comment your theory below!"
    fb = draw.textbbox((0, 0), footer, font=font_footer)
    draw.text(((w - (fb[2] - fb[0])) // 2, 920), footer, font=font_footer, fill=WHITE)

    img.save(out_path, "PNG")
    return out_path


def generate_channel_banner(out_path: Path = BANNER_PATH) -> Path:
    """Generate 2560x1440 YouTube channel banner with 1546x423 mobile/desktop safe zone centered."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 2560, 1440
    img = _draw_radial_bg(w, h)
    draw = ImageDraw.Draw(img)

    # Subtle gold framing lines for desktop safe area
    safe_left, safe_top = (w - 1546) // 2, (h - 423) // 2
    safe_right, safe_bottom = safe_left + 1546, safe_top + 423
    draw.line([(safe_left, safe_top + 12), (safe_right, safe_top + 12)], fill=GOLD_SOFT, width=3)
    draw.line([(safe_left, safe_bottom - 12), (safe_right, safe_bottom - 12)], fill=GOLD_SOFT, width=3)

    # Left emblem inside safe zone
    _draw_emblem(draw, safe_left + 160, h // 2, 105)

    # Brand title + tagline centered-right inside safe zone
    text_x = safe_left + 320
    font_brand = _load_font(104, bold=True)
    draw.text((text_x, safe_top + 38), "YADEEIN", font=font_brand, fill=WHITE)

    font_tag = _load_font(34, bold=True)
    draw.text((text_x, safe_top + 158), "STORIES  •  FACTS  •  MYSTERIES  •  TRUTHS", font=font_tag, fill=GOLD)

    font_pillars = _load_font(28, bold=False)
    draw.text(
        (text_x, safe_top + 225),
        "Aviation   |   Untold India   |   Human Mind   |   Myth vs Reality",
        font=font_pillars,
        fill=WHITE,
    )

    font_sched = _load_font(26, bold=True)
    draw.text(
        (text_x, safe_top + 288),
        "New Shorts Daily   •   Documentary Episodes Tue / Thu / Sun",
        font=font_sched,
        fill=MUTED,
    )

    img.save(out_path, "PNG", optimize=True)
    return out_path


if __name__ == "__main__":
    path = generate_channel_logo()
    banner = generate_channel_banner()
    print(f"Generated channel logo: {path}")
    print(f"Generated channel banner: {banner}")
