"""Vibrant Animated VFX Educational & Documentary Graphics Engine (v2).

Designed for crisp, colorful, glassmorphic 1080x1920 (Shorts) and 1920x1080 (Long)
presentations using pure Pillow (RGBA bloom, radial glows, kinetic easing,
animated vector diagrams) + FFmpeg — runs identically on Windows and Ubuntu CI.

Supported visual spec types inside topic JSON (`"visuals"` list):
- {"type": "hero",     "badge": "...", "title": "...", "subtitle": "...", "icon": "atom|cell|vector|wave|earth|rocket|plane|brain|clock|bulb|flask|chart|shield|book"}
- {"type": "stat",     "badge": "...", "value": 99, "decimals": 0, "prefix": "", "suffix": "%", "label": "...", "sub": "...", "fill": 0.85}
- {"type": "bars",     "title": "...", "items": [{"label": "A", "value": 10, "display": "10 km"}, ...], "highlight": 1, "caption": "..."}
- {"type": "compare",  "title": "...", "left": {"label": "MITOSIS", "tag": "2 CELLS", "points": [...]}, "right": {"label": "MEIOSIS", "tag": "4 CELLS", "points": [...]}, "caption": "..."}
- {"type": "flow",     "title": "...", "steps": ["Step 1", "Step 2", "Step 3", "Step 4"], "caption": "..."}
- {"type": "rule",     "badge": "MEMORY RULE", "code": "E-C-S", "points": ["...", "...", "..."], "caption": "..."}
- {"type": "timeline", "title": "...", "events": [{"year": "1985", "label": "..."}, ...], "caption": "..."}
- {"type": "orbit",    "title": "...", "center": "CORE", "nodes": ["A", "B", "C", "D"], "caption": "..."}
- {"type": "diagram",  "kind": "evaporation|cell|vector|atom|wave|airplane|dna|force|circuit|earth|brain", "title": "...", "labels": [...], "caption": "..."}
- {"type": "takeaway", "badge": "EXAM RECAP", "title": "...", "points": [...], "cta": "..."}
- {"type": "ai_image", "prompt": "..."}  (Pollinations fallback + Ken Burns + color grade)
"""

from __future__ import annotations

import math
import os
import subprocess
import urllib.parse
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_CANDIDATES_BOLD = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\calibrib.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]

FONT_CANDIDATES_REG = [
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\calibri.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]

# Colorful, high-contrast VFX palettes inspired by Kurzgesagt / Vox / reference Shorts
PALETTES: dict[str, dict] = {
    "scale_mystery": {
        "name": "scale_mystery",
        "bg1": (18, 10, 52),
        "bg2": (56, 22, 118),
        "bg3": (14, 34, 86),
        "accent": (255, 210, 63),
        "accent2": (56, 232, 255),
        "accent3": (255, 94, 179),
        "card": (28, 20, 68, 205),
        "text": (255, 255, 255),
        "muted": (205, 198, 244),
    },
    "analogy_explainer": {
        "name": "analogy_explainer",
        "bg1": (8, 34, 72),
        "bg2": (24, 62, 134),
        "bg3": (10, 92, 108),
        "accent": (0, 245, 196),
        "accent2": (255, 132, 92),
        "accent3": (196, 139, 255),
        "card": (14, 42, 86, 205),
        "text": (255, 255, 255),
        "muted": (194, 226, 248),
    },
    "exam_sprint": {
        "name": "exam_sprint",
        "bg1": (8, 32, 48),
        "bg2": (12, 74, 84),
        "bg3": (22, 48, 88),
        "accent": (255, 214, 68),
        "accent2": (0, 234, 158),
        "accent3": (77, 210, 255),
        "card": (12, 44, 58, 208),
        "text": (255, 255, 255),
        "muted": (192, 230, 234),
    },
    "business": {
        "name": "business",
        "bg1": (12, 24, 58),
        "bg2": (26, 48, 108),
        "bg3": (12, 62, 84),
        "accent": (255, 202, 58),
        "accent2": (0, 224, 184),
        "accent3": (255, 92, 108),
        "card": (18, 34, 74, 210),
        "text": (255, 255, 255),
        "muted": (196, 214, 242),
    },
    "psychology": {
        "name": "psychology",
        "bg1": (30, 14, 64),
        "bg2": (76, 28, 118),
        "bg3": (24, 34, 82),
        "accent": (255, 204, 86),
        "accent2": (212, 134, 255),
        "accent3": (255, 108, 166),
        "card": (42, 22, 82, 208),
        "text": (255, 255, 255),
        "muted": (218, 198, 244),
    },
    "aviation": {
        "name": "aviation",
        "bg1": (8, 28, 66),
        "bg2": (18, 68, 126),
        "bg3": (10, 88, 128),
        "accent": (255, 196, 52),
        "accent2": (76, 224, 255),
        "accent3": (255, 112, 92),
        "card": (14, 42, 88, 208),
        "text": (255, 255, 255),
        "muted": (192, 222, 248),
    },
    "history": {
        "name": "history",
        "bg1": (34, 20, 18),
        "bg2": (78, 42, 26),
        "bg3": (22, 52, 72),
        "accent": (255, 209, 102),
        "accent2": (72, 202, 228),
        "accent3": (240, 114, 78),
        "card": (46, 28, 26, 210),
        "text": (255, 248, 236),
        "muted": (232, 210, 186),
    },
    "science": {
        "name": "analogy_explainer",
        "bg1": (8, 34, 72),
        "bg2": (24, 62, 134),
        "bg3": (10, 92, 108),
        "accent": (0, 245, 196),
        "accent2": (255, 132, 92),
        "accent3": (196, 139, 255),
        "card": (14, 42, 86, 205),
        "text": (255, 255, 255),
        "muted": (194, 226, 248),
    },
    "maths": {
        "name": "exam_sprint",
        "bg1": (14, 22, 62),
        "bg2": (26, 56, 128),
        "bg3": (18, 86, 98),
        "accent": (255, 214, 68),
        "accent2": (0, 234, 158),
        "accent3": (255, 108, 168),
        "card": (18, 34, 78, 208),
        "text": (255, 255, 255),
        "muted": (196, 220, 246),
    },
    "default": {
        "name": "analogy_explainer",
        "bg1": (10, 30, 68),
        "bg2": (30, 56, 126),
        "bg3": (12, 86, 104),
        "accent": (255, 212, 64),
        "accent2": (0, 238, 192),
        "accent3": (198, 132, 255),
        "card": (16, 40, 82, 208),
        "text": (255, 255, 255),
        "muted": (196, 222, 246),
    },
}

_FONT_CACHE: dict[tuple[int, bool], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
_GLOW_CACHE: dict[tuple[int, tuple[int, int, int], int], Image.Image] = {}


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    key = (size, bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates = FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REG
    for path in candidates:
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, size)
                _FONT_CACHE[key] = f
                return f
            except OSError:
                continue
    f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _pick_palette(category: str = "") -> dict:
    c = (category or "").strip().lower()
    if c in PALETTES:
        return PALETTES[c]
    if any(k in c for k in ("scale", "cosmic", "space", "mystery", "universe", "planet")):
        return PALETTES["scale_mystery"]
    if any(k in c for k in ("analogy", "cell", "bio", "explainer", "chem", "physics", "science")):
        return PALETTES["analogy_explainer"]
    if any(k in c for k in ("exam", "sprint", "diagram", "revision", "math", "formula")):
        return PALETTES["exam_sprint"]
    if any(k in c for k in ("biz", "business", "money", "finance", "econ", "costco")):
        return PALETTES["business"]
    if any(k in c for k in ("psych", "mind", "behavior", "brain")):
        return PALETTES["psychology"]
    if any(k in c for k in ("aviat", "plane", "flight", "pilot", "aircraft")):
        return PALETTES["aviation"]
    if any(k in c for k in ("hist", "india", "rome", "ancient", "empire", "myth")):
        return PALETTES["history"]
    return PALETTES["default"]


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def _clamp_color(rgb: tuple[int, int, int], alpha: int = 255) -> tuple[int, int, int, int]:
    return (
        max(0, min(255, int(rgb[0]))),
        max(0, min(255, int(rgb[1]))),
        max(0, min(255, int(rgb[2]))),
        max(0, min(255, int(alpha))),
    )


def _lerp_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _get_glow_sprite(radius: int, color: tuple[int, int, int], alpha: int = 120) -> Image.Image:
    """Cached soft radial glow orb for fast volumetric VFX lighting."""
    r = max(24, int(radius))
    # Quantize radius to nearest 20px so cache hits stay high
    rq = max(40, (r // 20) * 20)
    key = (rq, color, alpha)
    if key in _GLOW_CACHE:
        return _GLOW_CACHE[key]
    size = rq * 2
    sprite = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(sprite)
    core_r = int(rq * 0.56)
    d.ellipse([rq - core_r, rq - core_r, rq + core_r, rq + core_r], fill=_clamp_color(color, alpha))
    sprite = sprite.filter(ImageFilter.GaussianBlur(radius=int(rq * 0.28)))
    _GLOW_CACHE[key] = sprite
    return sprite


def _paste_glow(canvas: Image.Image, cx: int, cy: int, radius: int, color: tuple[int, int, int], alpha: int = 120) -> None:
    sprite = _get_glow_sprite(radius, color, alpha)
    sw, sh = sprite.size
    canvas.alpha_composite(sprite, dest=(int(cx - sw // 2), int(cy - sh // 2)))


def _build_base_gradient(width: int, height: int, pal: dict) -> Image.Image:
    """Pre-render a smooth, vibrant diagonal multi-stop gradient base."""
    # Render at 1/8 resolution and upscale with BICUBIC for silky smooth banding-free gradients
    sw, sh = max(32, width // 8), max(32, height // 8)
    small = Image.new("RGBA", (sw, sh))
    px = small.load()
    b1, b2, b3 = pal["bg1"], pal["bg2"], pal["bg3"]
    for y in range(sh):
        fy = y / max(sh - 1, 1)
        for x in range(sw):
            fx = x / max(sw - 1, 1)
            diag = 0.65 * fy + 0.35 * fx
            if diag < 0.55:
                c = _lerp_rgb(b1, b2, diag / 0.55)
            else:
                c = _lerp_rgb(b2, b3, (diag - 0.55) / 0.45)
            px[x, y] = (c[0], c[1], c[2], 255)
    return small.resize((width, height), Image.Resampling.BICUBIC)


def _make_background(
    width: int,
    height: int,
    pal: dict,
    phase: float,
    base_grad: Image.Image,
    series_label: str = "",
) -> Image.Image:
    """Compose animated colorful VFX backdrop with glowing aurora orbs, particles, and grid/rings."""
    canvas = base_grad.copy()
    mode = pal.get("name", "analogy_explainer")

    # 1) Volumetric drifting aurora light orbs
    orb1_x = int(width * (0.20 + 0.10 * math.sin(phase * 2.0 * math.pi)))
    orb1_y = int(height * (0.18 + 0.06 * math.cos(phase * 2.0 * math.pi)))
    orb2_x = int(width * (0.82 - 0.10 * math.cos(phase * 2.0 * math.pi)))
    orb2_y = int(height * (0.76 + 0.06 * math.sin(phase * 2.0 * math.pi)))
    orb3_x = int(width * (0.52 + 0.08 * math.sin(phase * 2.0 * math.pi + 1.4)))
    orb3_y = int(height * (0.46 + 0.05 * math.cos(phase * 2.0 * math.pi + 0.8)))

    r_big = int(min(width, height) * 0.48)
    r_med = int(min(width, height) * 0.34)
    _paste_glow(canvas, orb1_x, orb1_y, r_big, pal["accent2"], alpha=95)
    _paste_glow(canvas, orb2_x, orb2_y, r_big, pal["accent3"], alpha=85)
    _paste_glow(canvas, orb3_x, orb3_y, r_med, pal["accent"], alpha=55)

    # 2) Overlay vector VFX layer
    fx = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(fx)

    if mode == "scale_mystery":
        # Cosmic twinkling starfield + glowing orbital arcs
        for k in range(60):
            sx = int((k * 197 + phase * 65 * (1 + k % 3)) % width)
            sy = int((k * 313 + (k % 7) * 23) % height)
            tw = 0.45 + 0.55 * math.sin(phase * 4.0 * math.pi + k * 0.9)
            r = 2 + int(tw * (5 if k % 9 == 0 else 3))
            scol = pal["accent"] if k % 8 == 0 else (pal["accent2"] if k % 5 == 0 else (255, 255, 255))
            d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=_clamp_color(scol, int(110 + 130 * tw)))
        cx, cy = int(width * 0.5), int(height * 0.45)
        for ri, mult in enumerate((0.28, 0.40, 0.52)):
            rr = int(min(width, height) * (mult + 0.015 * math.sin(phase * 2 * math.pi + ri)))
            col = pal["accent2"] if ri % 2 == 0 else pal["accent3"]
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=_clamp_color(col, 62), width=2)
    elif mode == "exam_sprint":
        # Crisp animated blueprint grid + corner brackets + scanning line
        gap = max(76, width // 11)
        ox = int((phase * gap * 0.7) % gap)
        oy = int((phase * gap * 0.35) % gap)
        gc = _clamp_color(pal["accent2"], 34)
        for x in range(-gap, width + gap, gap):
            d.line([(x + ox, 0), (x + ox, height)], fill=gc, width=1)
        for y in range(-gap, height + gap, gap):
            d.line([(0, y + oy), (width, y + oy)], fill=gc, width=1)
        # Soft horizontal scanner shimmer
        scan_y = int(((phase * 1.15) % 1.0) * height)
        d.rectangle([0, scan_y - 3, width, scan_y + 3], fill=_clamp_color(pal["accent2"], 45))
        # Corner reticles
        pad, arm = 42, 48
        bc = _clamp_color(pal["accent"], 130)
        for px, py, dx, dy in (
            (pad, pad, 1, 1),
            (width - pad, pad, -1, 1),
            (pad, height - pad, 1, -1),
            (width - pad, height - pad, -1, -1),
        ):
            d.line([(px, py), (px + dx * arm, py)], fill=bc, width=4)
            d.line([(px, py), (px, py + dy * arm)], fill=bc, width=4)
    else:
        # Vibrant floating translucent science/bokeh rings + rising sparkles
        for k in range(22):
            ox = int((k * 239 + math.sin(phase * 2 * math.pi + k) * 42) % width)
            oy = int((k * 347 - phase * 120 * (0.55 + (k % 4) * 0.2)) % height)
            r = 18 + (k % 5) * 14
            col = pal["accent"] if k % 3 == 0 else (pal["accent2"] if k % 3 == 1 else pal["accent3"])
            d.ellipse([ox - r, oy - r, ox + r, oy + r], outline=_clamp_color(col, 68), width=3)
            if k % 3 == 0:
                ir = max(6, r // 3)
                d.ellipse([ox - ir, oy - ir, ox + ir, oy + ir], fill=_clamp_color(col, 42))
        # Floating micro dots
        for k in range(28):
            dx = int((k * 173 + phase * 35) % width)
            dy = int((k * 281 - phase * 90) % height)
            dr = 3 + (k % 3) * 2
            d.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=_clamp_color((255, 255, 255), 85))

    # 3) Clean top brand/series pill (NOT subtitles — clean presentation header!)
    is_short = height > width
    if series_label:
        f_hdr = _load_font(28 if is_short else 24, True)
        label_txt = series_label.upper()
        bbox = d.textbbox((0, 0), label_txt, font=f_hdr)
        tw = bbox[2] - bbox[0]
        ph = 52 if is_short else 44
        pw = tw + 56
        py = 72 if is_short else 36
        px0 = width // 2 - pw // 2
        d.rounded_rectangle(
            [px0, py, px0 + pw, py + ph],
            radius=ph // 2,
            fill=_clamp_color(pal["bg1"], 175),
            outline=_clamp_color(pal["accent2"], 165),
            width=2,
        )
        # Small glowing indicator dot
        dot_r = 6
        d.ellipse([px0 + 20 - dot_r, py + ph // 2 - dot_r, px0 + 20 + dot_r, py + ph // 2 + dot_r], fill=_clamp_color(pal["accent"], 255))
        d.text((px0 + 36, py + (ph - (bbox[3] - bbox[1])) // 2 - 2), label_txt, font=f_hdr, fill=_clamp_color(pal["text"], 245))

    canvas.alpha_composite(fx)
    return canvas


def _draw_glass_card(
    canvas: Image.Image,
    box: tuple[int, int, int, int],
    radius: int,
    pal: dict,
    outline_color: tuple[int, int, int] | None = None,
    outline_width: int = 3,
    fill_override: tuple[int, int, int, int] | None = None,
    shadow: bool = True,
) -> None:
    x0, y0, x1, y1 = [int(v) for v in box]
    if x1 <= x0 + 4 or y1 <= y0 + 4:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if shadow:
        d.rounded_rectangle([x0 + 6, y0 + 12, x1 + 6, y1 + 12], radius=radius, fill=(0, 0, 0, 105))
    fill = fill_override if fill_override is not None else pal["card"]
    ocol = _clamp_color(outline_color or pal["accent2"], 220)
    d.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill, outline=ocol, width=outline_width)
    # Subtle top glass highlight strip
    hl_h = max(4, (y1 - y0) // 10)
    d.rounded_rectangle(
        [x0 + 4, y0 + 3, x1 - 4, y0 + hl_h],
        radius=max(2, radius // 2),
        fill=(255, 255, 255, 24),
    )
    canvas.alpha_composite(layer)


def _draw_centered_text(draw: ImageDraw.ImageDraw, text: str, cx: int, y: int, font, fill) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((cx - tw // 2, y), text, font=font, fill=fill)
    return th


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = (text or "").split()
    if not words:
        return []
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        test = f"{cur} {w}"
        if draw.textbbox((0, 0), test, font=font)[2] <= max_width:
            cur = test
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def _draw_pill(draw: ImageDraw.ImageDraw, cx: int, y: int, text: str, font, bg_rgb: tuple[int, int, int], fg_rgb: tuple[int, int, int], pad_x: int = 36, height: int = 56) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pw = tw + pad_x * 2
    draw.rounded_rectangle([cx - pw // 2, y, cx + pw // 2, y + height], radius=height // 2, fill=_clamp_color(bg_rgb, 255))
    draw.text((cx - tw // 2, y + (height - th) // 2 - 2), text, font=font, fill=_clamp_color(fg_rgb, 255))
    return height


def _draw_caption_footer(canvas: Image.Image, draw: ImageDraw.ImageDraw, caption: str, pal: dict, is_short: bool, y: int) -> None:
    if not caption:
        return
    w = canvas.width
    f_cap = _load_font(36 if is_short else 28, True)
    lines = _wrap_text(draw, caption, f_cap, int(w * 0.80))
    line_h = 44 if is_short else 36
    box_h = len(lines) * line_h + 34
    box_w = int(w * (0.86 if is_short else 0.72))
    cx = w // 2
    _draw_glass_card(canvas, (cx - box_w // 2, y, cx + box_w // 2, y + box_h), 24, pal, outline_color=pal["accent"], outline_width=2, shadow=False)
    d2 = ImageDraw.Draw(canvas)
    ty = y + 16
    for ln in lines:
        ty += _draw_centered_text(d2, ln, cx, ty, f_cap, _clamp_color(pal["accent"], 255)) + 6


# ---------------------------------------------------------------------------
# Vector Icon & Educational Diagram Renderers
# ---------------------------------------------------------------------------

def _draw_vector_illustration(canvas: Image.Image, kind: str, cx: int, cy: int, size: int, pal: dict, p: float, labels: list[str] | None = None) -> None:
    """Draw colorful, animated vector scientific/educational illustrations."""
    fx = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(fx)
    r = size // 2
    k = (kind or "atom").strip().lower()
    pulse = 0.5 + 0.5 * math.sin(p * 4.0 * math.pi)
    a1, a2, a3 = pal["accent"], pal["accent2"], pal["accent3"]

    _paste_glow(canvas, cx, cy, int(r * 1.15), a2, alpha=90)

    if k in ("atom", "scale", "physics"):
        # Glowing nucleus + 3 tilted orbital paths + moving electrons
        nr = int(r * (0.20 + 0.03 * pulse))
        d.ellipse([cx - nr, cy - nr, cx + nr, cy + nr], fill=_clamp_color(a1, 255), outline=(255, 255, 255, 220), width=4)
        for oi, (ang_deg, col) in enumerate([(0, a2), (60, a3), (-60, a1)]):
            rx, ry = int(r * 0.92), int(r * 0.36)
            pts = []
            ang_rad = math.radians(ang_deg + p * 18)
            ca, sa = math.cos(ang_rad), math.sin(ang_rad)
            for s in range(64):
                th = s * 2 * math.pi / 64
                lx, ly = rx * math.cos(th), ry * math.sin(th)
                pts.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
            d.line(pts + [pts[0]], fill=_clamp_color(col, 210), width=5)
            # Orbiting electron
            et = p * 2.5 * math.pi + oi * 2.1
            ex, ey = rx * math.cos(et), ry * math.sin(et)
            px = cx + ex * ca - ey * sa
            py = cy + ex * sa + ey * ca
            er = 14
            d.ellipse([px - er, py - er, px + er, py + er], fill=(255, 255, 255, 255), outline=_clamp_color(col, 255), width=4)

    elif k in ("evaporation", "matka", "heat", "flask"):
        # Terracotta clay pot (matka) with tiny pores, water waves, & rising animated evaporation droplets
        pw, ph = int(r * 1.1), int(r * 1.05)
        pot_col = (214, 108, 68)
        pot_hi = (242, 148, 102)
        # Neck
        nw, nh = int(pw * 0.48), int(ph * 0.28)
        d.rounded_rectangle([cx - nw // 2, cy - ph // 2, cx + nw // 2, cy - ph // 2 + nh + 18], radius=18, fill=_clamp_color(pot_col, 255), outline=_clamp_color(pot_hi, 255), width=4)
        # Body
        by0 = cy - ph // 2 + nh
        d.ellipse([cx - pw // 2, by0 - 20, cx + pw // 2, by0 + ph], fill=_clamp_color(pot_col, 255), outline=_clamp_color(pot_hi, 255), width=5)
        # Rim
        d.rounded_rectangle([cx - nw // 2 - 14, cy - ph // 2 - 10, cx + nw // 2 + 14, cy - ph // 2 + 22], radius=14, fill=_clamp_color(pot_hi, 255))
        # Cool water band inside / droplets
        d.arc([cx - pw // 2 + 22, by0 + 26, cx + pw // 2 - 22, by0 + ph - 26], start=15, end=165, fill=_clamp_color(a2, 235), width=10)
        # Rising evaporation droplets & wavy heat arrows
        for i in range(6):
            side = -1 if i % 2 == 0 else 1
            base_x = cx + side * int(pw * (0.44 + 0.14 * (i // 2)))
            frac = (p * 1.2 + i * 0.19) % 1.0
            dy = by0 + int(ph * 0.55) - int(frac * ph * 0.95)
            dx = base_x + int(math.sin(frac * 4 * math.pi + i) * 14)
            dr = int(12 * (1.0 - 0.35 * frac))
            alpha = int(245 * (1.0 - frac * 0.75))
            d.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=_clamp_color(a2, alpha))
            d.polygon([(dx - dr + 2, dy - 2), (dx + dr - 2, dy - 2), (dx, dy - dr * 2)], fill=_clamp_color(a2, alpha))

    elif k in ("cell", "mitosis", "bio", "dna"):
        # Animated dividing cell: starts as 1 cell, pinches apart into 2 glowing daughter cells!
        sep = _ease_out_cubic(max(0.0, min(1.0, (p - 0.15) / 0.65))) * (r * 0.52)
        cr = int(r * (0.58 - 0.10 * (sep / max(1, r * 0.52))))
        for sgn, col in ((-1, a1), (1, a2)):
            ccx = int(cx + sgn * sep)
            d.ellipse([ccx - cr, cy - cr, ccx + cr, cy + cr], fill=_clamp_color(pal["bg2"], 220), outline=_clamp_color(col, 255), width=6)
            nr = int(cr * 0.38)
            d.ellipse([ccx - nr, cy - nr, ccx + nr, cy + nr], fill=_clamp_color(a3, 210), outline=(255, 255, 255, 220), width=3)
            # Organelle dots
            for oi in range(5):
                ang = oi * 1.25 + p * 2.5
                ox = ccx + int(cr * 0.64 * math.cos(ang))
                oy = cy + int(cr * 0.64 * math.sin(ang))
                d.ellipse([ox - 7, oy - 7, ox + 7, oy + 7], fill=_clamp_color(a1 if oi % 2 == 0 else a2, 235))

    elif k in ("vector", "motion", "distance", "displacement"):
        # Curved Distance path (dashed coral) vs straight Displacement vector arrow (neon cyan/gold)
        sx, sy = cx - int(r * 0.85), cy + int(r * 0.30)
        ex, ey = cx + int(r * 0.85), cy - int(r * 0.25)
        steps = 40
        prog = int(steps * _ease_out_cubic(min(1.0, p / 0.72)))
        curve_pts = []
        for i in range(max(2, prog)):
            t = i / (steps - 1)
            px = sx + (ex - sx) * t
            py = sy + (ey - sy) * t - math.sin(t * math.pi) * (r * 0.72)
            curve_pts.append((px, py))
        if len(curve_pts) >= 2:
            d.line(curve_pts, fill=_clamp_color(a3, 240), width=10)
        # Straight Displacement vector arrow
        vp = _ease_out_cubic(max(0.0, min(1.0, (p - 0.18) / 0.55)))
        vx = sx + (ex - sx) * vp
        vy = sy + (ey - sy) * vp
        d.line([(sx, sy), (vx, vy)], fill=_clamp_color(a1, 255), width=12)
        if vp > 0.2:
            ang = math.atan2(ey - sy, ex - sx)
            ah = 26
            p1 = (vx - ah * math.cos(ang - 0.5), vy - ah * math.sin(ang - 0.5))
            p2 = (vx - ah * math.cos(ang + 0.5), vy - ah * math.sin(ang + 0.5))
            d.polygon([(vx, vy), p1, p2], fill=_clamp_color(a1, 255))
        # Start & End nodes
        d.ellipse([sx - 18, sy - 18, sx + 18, sy + 18], fill=_clamp_color(a2, 255), outline=(255, 255, 255, 255), width=4)
        d.ellipse([ex - 18, ey - 18, ex + 18, ey + 18], fill=_clamp_color(a1, 255), outline=(255, 255, 255, 255), width=4)

    elif k in ("wave", "sound", "light"):
        # Multi-layered glowing animated sine waves
        w_span = int(r * 1.9)
        x0 = cx - w_span // 2
        for wi, (amp, freq, col, ph_shift) in enumerate([
            (r * 0.48, 2.2, a1, 0.0),
            (r * 0.34, 3.0, a2, 1.4),
            (r * 0.22, 4.0, a3, 2.6),
        ]):
            pts = []
            for s in range(90):
                t = s / 89.0
                px = x0 + t * w_span
                env = math.sin(t * math.pi)
                py = cy + math.sin(t * freq * 2 * math.pi - p * 4 * math.pi + ph_shift) * amp * env
                pts.append((px, py))
            d.line(pts, fill=_clamp_color(col, 235 - wi * 35), width=10 - wi * 2)

    elif k in ("airplane", "plane", "aviation"):
        # Stylized sleek jet wing + glowing airflow lift streamlines
        for li in range(5):
            ly = cy - int(r * 0.55) + li * int(r * 0.28)
            pts = []
            for s in range(44):
                t = s / 43.0
                px = cx - r + t * (2 * r)
                bump = math.exp(-((t - 0.5) ** 2) / 0.08) * (34 if li < 3 else -16)
                py = ly - bump + math.sin(t * 6 - p * 6) * 5
                pts.append((px, py))
            col = a2 if li < 3 else a3
            d.line(pts, fill=_clamp_color(col, 210), width=5)
        # Airfoil shape
        wing = [
            (cx - int(r * 0.65), cy + 16),
            (cx - int(r * 0.25), cy - 42),
            (cx + int(r * 0.15), cy - 36),
            (cx + int(r * 0.72), cy + 12),
            (cx - int(r * 0.20), cy + 28),
        ]
        d.polygon(wing, fill=_clamp_color(a1, 255), outline=(255, 255, 255, 240), width=4)

    elif k in ("force", "rocket", "energy", "bulb", "chart", "brain", "clock", "earth", "globe", "book", "shield"):
        # Stylized glowing orbital globe / emblem badge with dynamic vector rings
        cr = int(r * 0.62)
        d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=_clamp_color(pal["bg2"], 220), outline=_clamp_color(a2, 255), width=6)
        # Rotating outer dashed arcs
        for ai in range(3):
            rr = int(r * (0.78 + ai * 0.10))
            st = (p * 180 + ai * 115) % 360
            col = a1 if ai == 0 else (a2 if ai == 1 else a3)
            d.arc([cx - rr, cy - rr, cx + rr, cy + rr], start=st, end=st + 110, fill=_clamp_color(col, 210), width=6)
        if k in ("earth", "globe"):
            d.ellipse([cx - cr // 2, cy - cr, cx + cr // 2, cy + cr], outline=_clamp_color(a1, 200), width=4)
            d.line([(cx - cr, cy), (cx + cr, cy)], fill=_clamp_color(a1, 200), width=4)
            d.ellipse([cx - cr, cy - cr // 2, cx + cr, cy + cr // 2], outline=_clamp_color(a2, 180), width=3)
        elif k in ("clock",):
            ang_m = p * 2.0 * math.pi - math.pi / 2
            ang_h = p * 0.4 * math.pi - math.pi / 2
            d.line([(cx, cy), (cx + math.cos(ang_m) * cr * 0.68, cy + math.sin(ang_m) * cr * 0.68)], fill=_clamp_color(a1, 255), width=9)
            d.line([(cx, cy), (cx + math.cos(ang_h) * cr * 0.45, cy + math.sin(ang_h) * cr * 0.45)], fill=(255, 255, 255, 255), width=11)
        elif k in ("chart",):
            for bi, bh in enumerate((0.40, 0.72, 0.56, 0.94)):
                bx = cx - int(cr * 0.62) + bi * int(cr * 0.42)
                top = cy + int(cr * 0.48) - int(cr * 0.90 * bh * _ease_out_cubic(min(1.0, p / 0.6)))
                col = a1 if bi == 3 else a2
                d.rounded_rectangle([bx, top, bx + int(cr * 0.28), cy + int(cr * 0.48)], radius=8, fill=_clamp_color(col, 245))
        elif k in ("brain", "bulb", "rocket", "force", "energy", "shield", "book"):
            # Crisp central star/spark emblem
            pts = []
            for s in range(10):
                ang = s * math.pi / 5 - math.pi / 2 + p * 0.4
                rr = cr * (0.58 if s % 2 == 0 else 0.28)
                pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
            d.polygon(pts, fill=_clamp_color(a1, 255), outline=(255, 255, 255, 240), width=3)

    else:
        # Generic sleek circuit/node network
        nodes = []
        for ni in range(6):
            ang = ni * math.pi / 3 + p * 0.8
            nx = cx + int(r * 0.65 * math.cos(ang))
            ny = cy + int(r * 0.65 * math.sin(ang))
            nodes.append((nx, ny))
        for ni in range(6):
            d.line([nodes[ni], nodes[(ni + 1) % 6]], fill=_clamp_color(a2, 200), width=5)
            d.line([(cx, cy), nodes[ni]], fill=_clamp_color(a3, 150), width=3)
        for ni, (nx, ny) in enumerate(nodes):
            col = a1 if ni % 2 == 0 else a2
            d.ellipse([nx - 18, ny - 18, nx + 18, ny + 18], fill=_clamp_color(col, 255), outline=(255, 255, 255, 230), width=3)
        d.ellipse([cx - 28, cy - 28, cx + 28, cy + 28], fill=_clamp_color(a1, 255), outline=(255, 255, 255, 255), width=4)

    # Optional clean label badges below diagram
    if labels:
        f_lbl = _load_font(30, True)
        n = min(3, len(labels))
        span = int(size * 1.15)
        start_x = cx - span // 2
        ly = cy + int(r * 0.92) + 18
        for idx in range(n):
            lx = cx if n == 1 else int(start_x + idx * (span / max(1, n - 1)))
            col = a1 if idx == 0 else (a2 if idx == 1 else a3)
            _draw_pill(d, lx, ly, labels[idx], f_lbl, col, pal["bg1"], pad_x=24, height=48)

    canvas.alpha_composite(fx)


# ---------------------------------------------------------------------------
# Slide Frame Renderers (10 Rich Presentation Types)
# ---------------------------------------------------------------------------

def _render_hero(width: int, height: int, spec: dict, pal: dict, p: float, base_grad: Image.Image, series_label: str) -> Image.Image:
    ep = _ease_out_back(min(1.0, p / 0.55))
    canvas = _make_background(width, height, pal, phase=p * 0.8, base_grad=base_grad, series_label=series_label)
    cx = width // 2
    is_short = height > width

    icon_size = 380 if is_short else 310
    icon_y = int(height * (0.29 if is_short else 0.34))
    _draw_vector_illustration(canvas, spec.get("icon", "atom"), cx, icon_y, icon_size, pal, p)

    d = ImageDraw.Draw(canvas)
    badge = (spec.get("badge") or "CONCEPT BREAKDOWN").upper()
    f_badge = _load_font(32 if is_short else 26, True)
    by = icon_y + int(icon_size * 0.58)
    _draw_pill(d, cx, by, badge, f_badge, pal["accent"], pal["bg1"], pad_x=40, height=58 if is_short else 48)

    f_title = _load_font(78 if is_short else 68, True)
    f_sub = _load_font(40 if is_short else 34, False)
    ty = by + (92 if is_short else 74) + int((1.0 - min(1.0, ep)) * 34)
    title = spec.get("title") or ""
    for ln in _wrap_text(d, title, f_title, int(width * 0.86)):
        ty += _draw_centered_text(d, ln, cx, ty, f_title, _clamp_color(pal["text"], 255)) + 14

    # Animated glowing underline
    line_w = int(width * 0.42 * _ease_out_cubic(min(1.0, p / 0.55)))
    d.rounded_rectangle([cx - line_w // 2, ty + 24, cx + line_w // 2, ty + 34], radius=5, fill=_clamp_color(pal["accent2"], 255))

    if spec.get("subtitle"):
        sy = ty + 62
        for ln in _wrap_text(d, spec["subtitle"], f_sub, int(width * 0.80)):
            sy += _draw_centered_text(d, ln, cx, sy, f_sub, _clamp_color(pal["muted"], 245)) + 10
    return canvas


def _render_stat(width: int, height: int, spec: dict, pal: dict, p: float, base_grad: Image.Image, series_label: str) -> Image.Image:
    ep = _ease_out_cubic(min(1.0, p / 0.58))
    canvas = _make_background(width, height, pal, phase=p * 0.75, base_grad=base_grad, series_label=series_label)
    cx = width // 2
    is_short = height > width

    ring_cy = int(height * (0.40 if is_short else 0.44))
    ring_r = 250 if is_short else 210
    _paste_glow(canvas, cx, ring_cy, int(ring_r * 1.45), pal["accent"], alpha=85)

    # Glass circular gauge
    d = ImageDraw.Draw(canvas)
    d.ellipse([cx - ring_r, ring_cy - ring_r, cx + ring_r, ring_cy + ring_r], fill=_clamp_color(pal["bg1"], 175), outline=_clamp_color(pal["muted"], 75), width=18)
    fill_pct = max(0.05, min(1.0, float(spec.get("fill", 0.85)))) * ep
    d.arc([cx - ring_r, ring_cy - ring_r, cx + ring_r, ring_cy + ring_r], start=-90, end=-90 + fill_pct * 360.0, fill=_clamp_color(pal["accent"], 255), width=22)

    badge = (spec.get("badge") or "KEY METRIC").upper()
    f_badge = _load_font(32 if is_short else 26, True)
    _draw_pill(d, cx, ring_cy - ring_r - 92, badge, f_badge, pal["accent2"], pal["bg1"], pad_x=38, height=54)

    target = float(spec.get("value", 100))
    cur_val = target * ep
    if int(spec.get("decimals", 0)) > 0:
        num_str = f"{cur_val:.{int(spec['decimals'])}f}"
    else:
        num_str = f"{int(round(cur_val)):,}"
    display = f"{spec.get('prefix', '')}{num_str}{spec.get('suffix', '')}"

    f_val = _load_font(128 if len(display) <= 6 else 92, True)
    vh = d.textbbox((0, 0), display, font=f_val)[3]
    _draw_centered_text(d, display, cx, ring_cy - vh // 2 - 8, f_val, _clamp_color(pal["accent"], 255))

    # Label card below gauge
    f_lbl = _load_font(56 if is_short else 44, True)
    f_sub = _load_font(36 if is_short else 30, False)
    card_w = int(width * (0.86 if is_short else 0.68))
    card_y = ring_cy + ring_r + 68
    card_h = 200 if is_short else 160
    _draw_glass_card(canvas, (cx - card_w // 2, card_y, cx + card_w // 2, card_y + card_h), 28, pal, outline_color=pal["accent2"], outline_width=3)
    d2 = ImageDraw.Draw(canvas)
    ly = card_y + 34
    for ln in _wrap_text(d2, spec.get("label", ""), f_lbl, card_w - 64):
        ly += _draw_centered_text(d2, ln, cx, ly, f_lbl, _clamp_color(pal["text"], 255)) + 10
    if spec.get("sub"):
        sy = ly + 8
        for ln in _wrap_text(d2, spec["sub"], f_sub, card_w - 64):
            sy += _draw_centered_text(d2, ln, cx, sy, f_sub, _clamp_color(pal["muted"], 240)) + 6
    return canvas


def _render_bars(width: int, height: int, spec: dict, pal: dict, p: float, base_grad: Image.Image, series_label: str) -> Image.Image:
    ep = _ease_out_back(min(1.0, p / 0.58))
    ep_clamped = _ease_out_cubic(min(1.0, p / 0.58))
    canvas = _make_background(width, height, pal, phase=p * 0.7, base_grad=base_grad, series_label=series_label)
    cx = width // 2
    is_short = height > width

    d = ImageDraw.Draw(canvas)
    f_title = _load_font(58 if is_short else 46, True)
    y = int(height * (0.14 if is_short else 0.14))
    for ln in _wrap_text(d, (spec.get("title") or "COMPARISON").upper(), f_title, int(width * 0.86)):
        y += _draw_centered_text(d, ln, cx, y, f_title, _clamp_color(pal["text"], 255)) + 10

    items = spec.get("items") or []
    highlight = int(spec.get("highlight", max(0, len(items) - 1)))
    max_val = max((float(i.get("value", 1)) for i in items), default=1.0)

    chart_x0 = int(width * 0.11)
    chart_x1 = int(width * 0.89)
    chart_y0 = y + (56 if is_short else 36)
    chart_y1 = int(height * (0.71 if is_short else 0.74))
    _draw_glass_card(canvas, (chart_x0 - 24, chart_y0 - 20, chart_x1 + 24, chart_y1 + 92), 30, pal, outline_color=pal["accent2"], outline_width=2)

    d2 = ImageDraw.Draw(canvas)
    # Subtle horizontal gridlines
    for gi in range(1, 4):
        gy = chart_y1 - int((chart_y1 - chart_y0 - 50) * (gi / 3.0))
        d2.line([(chart_x0 + 14, gy), (chart_x1 - 14, gy)], fill=(255, 255, 255, 36), width=2)
    d2.line([(chart_x0 + 10, chart_y1), (chart_x1 - 10, chart_y1)], fill=_clamp_color(pal["muted"], 180), width=4)

    n = max(1, len(items))
    slot_w = (chart_x1 - chart_x0) / n
    bar_w = int(slot_w * (0.58 if n <= 3 else 0.66))
    bar_colors = [pal["accent2"], pal["accent3"], pal["accent"], (255, 132, 92)]
    f_val = _load_font(44 if is_short else 36, True)
    f_lbl = _load_font(36 if is_short else 28, True)

    for idx, item in enumerate(items):
        val = max(0.0, float(item.get("value", 0)))
        bar_h = int((val / max_val) * (chart_y1 - chart_y0 - 110) * max(0.0, min(1.06, ep)))
        bx0 = int(chart_x0 + idx * slot_w + (slot_w - bar_w) / 2)
        bx1 = bx0 + bar_w
        by0 = chart_y1 - max(18, bar_h)
        is_hi = idx == highlight
        col = pal["accent"] if is_hi else bar_colors[idx % len(bar_colors)]
        if is_hi:
            _paste_glow(canvas, (bx0 + bx1) // 2, (by0 + chart_y1) // 2, int(bar_w * 0.9), pal["accent"], alpha=70)
            d2 = ImageDraw.Draw(canvas)
        d2.rounded_rectangle([bx0, by0, bx1, chart_y1], radius=18, fill=_clamp_color(col, 245))
        if is_hi:
            d2.rounded_rectangle([bx0 - 4, by0 - 4, bx1 + 4, chart_y1], radius=20, outline=(255, 255, 255, 245), width=4)
        disp = item.get("display", str(item.get("value", "")))
        if ep_clamped > 0.15:
            _draw_centered_text(d2, disp, (bx0 + bx1) // 2, by0 - 58, f_val, _clamp_color(col, 255))
        _draw_centered_text(d2, item.get("label", ""), (bx0 + bx1) // 2, chart_y1 + 24, f_lbl, _clamp_color(pal["text"], 250))

    if spec.get("caption"):
        _draw_caption_footer(canvas, d2, spec["caption"], pal, is_short, chart_y1 + 128)
    return canvas


def _render_compare(width: int, height: int, spec: dict, pal: dict, p: float, base_grad: Image.Image, series_label: str) -> Image.Image:
    ep = _ease_out_cubic(min(1.0, p / 0.55))
    canvas = _make_background(width, height, pal, phase=p * 0.72, base_grad=base_grad, series_label=series_label)
    cx = width // 2
    is_short = height > width

    d = ImageDraw.Draw(canvas)
    f_title = _load_font(56 if is_short else 44, True)
    y = int(height * (0.14 if is_short else 0.13))
    for ln in _wrap_text(d, (spec.get("title") or "COMPARE").upper(), f_title, int(width * 0.86)):
        y += _draw_centered_text(d, ln, cx, y, f_title, _clamp_color(pal["text"], 255)) + 10

    left = spec.get("left") or {"label": "A", "points": []}
    right = spec.get("right") or {"label": "B", "points": []}
    f_hdr = _load_font(44 if is_short else 36, True)
    f_tag = _load_font(28 if is_short else 24, True)
    f_pt = _load_font(34 if is_short else 28, False)

    if is_short:
        card_w = int(width * 0.86)
        card_h = 390
        gap = 78
        y_top = y + 48
        for idx, (side, col) in enumerate(((left, pal["accent2"]), (right, pal["accent"]))):
            cy0 = y_top + idx * (card_h + gap)
            slide = int((1.0 - ep) * (80 if idx == 0 else -80))
            _draw_glass_card(canvas, (cx - card_w // 2 + slide, cy0, cx + card_w // 2 + slide, cy0 + card_h), 28, pal, outline_color=col, outline_width=4)
            dd = ImageDraw.Draw(canvas)
            dd.text((cx - card_w // 2 + slide + 40, cy0 + 30), side.get("label", "").upper(), font=f_hdr, fill=_clamp_color(col, 255))
            if side.get("tag"):
                _draw_pill(dd, cx + card_w // 2 + slide - 128, cy0 + 28, side["tag"].upper(), f_tag, col, pal["bg1"], pad_x=22, height=44)
            py = cy0 + 104
            for pt in (side.get("points") or [])[:4]:
                dd.ellipse([cx - card_w // 2 + slide + 42, py + 12, cx - card_w // 2 + slide + 58, py + 28], fill=_clamp_color(col, 255))
                dd.text((cx - card_w // 2 + slide + 78, py), pt, font=f_pt, fill=_clamp_color(pal["text"], 250))
                py += 60
        # Glowing VS badge between cards
        vs_y = y_top + card_h + gap // 2
        _paste_glow(canvas, cx, vs_y, 70, pal["accent3"], alpha=110)
        dd = ImageDraw.Draw(canvas)
        dd.ellipse([cx - 46, vs_y - 46, cx + 46, vs_y + 46], fill=_clamp_color(pal["accent3"], 255), outline=(255, 255, 255, 255), width=4)
        _draw_centered_text(dd, "VS", cx, vs_y - 24, _load_font(38, True), pal["bg1"])
        footer_y = y_top + 2 * card_h + gap + 56
    else:
        total_w = int(width * 0.86)
        gap = 72
        cw = (total_w - gap) // 2
        cy0 = y + 48
        ch = int(height * 0.50)
        for idx, (side, col) in enumerate(((left, pal["accent2"]), (right, pal["accent"]))):
            cx0 = (width - total_w) // 2 + idx * (cw + gap)
            _draw_glass_card(canvas, (cx0, cy0, cx0 + cw, cy0 + ch), 28, pal, outline_color=col, outline_width=4)
            dd = ImageDraw.Draw(canvas)
            dd.text((cx0 + 36, cy0 + 30), side.get("label", "").upper(), font=f_hdr, fill=_clamp_color(col, 255))
            py = cy0 + 104
            for pt in (side.get("points") or [])[:5]:
                dd.ellipse([cx0 + 36, py + 11, cx0 + 52, py + 27], fill=_clamp_color(col, 255))
                dd.text((cx0 + 70, py), pt, font=f_pt, fill=_clamp_color(pal["text"], 250))
                py += 58
        dd = ImageDraw.Draw(canvas)
        vs_y = cy0 + ch // 2
        dd.ellipse([cx - 44, vs_y - 44, cx + 44, vs_y + 44], fill=_clamp_color(pal["accent3"], 255), outline=(255, 255, 255, 255), width=4)
        _draw_centered_text(dd, "VS", cx, vs_y - 22, _load_font(36, True), pal["bg1"])
        footer_y = cy0 + ch + 38

    if spec.get("caption"):
        _draw_caption_footer(canvas, ImageDraw.Draw(canvas), spec["caption"], pal, is_short, footer_y)
    return canvas


def _render_flow(width: int, height: int, spec: dict, pal: dict, p: float, base_grad: Image.Image, series_label: str) -> Image.Image:
    canvas = _make_background(width, height, pal, phase=p * 0.75, base_grad=base_grad, series_label=series_label)
    cx = width // 2
    is_short = height > width

    d = ImageDraw.Draw(canvas)
    f_title = _load_font(56 if is_short else 44, True)
    f_step = _load_font(42 if is_short else 32, True)
    f_num = _load_font(36 if is_short else 28, True)

    y = int(height * (0.14 if is_short else 0.14))
    for ln in _wrap_text(d, (spec.get("title") or "HOW IT WORKS").upper(), f_title, int(width * 0.86)):
        y += _draw_centered_text(d, ln, cx, y, f_title, _clamp_color(pal["text"], 255)) + 10

    steps = spec.get("steps") or []
    n = max(1, len(steps))
    if is_short:
        box_w = int(width * 0.80)
        box_h = 132
        gap = 64
        sy = y + 58
        for idx, s in enumerate(steps):
            active = p >= (idx / n) * 0.72
            is_last = idx == n - 1
            col = pal["accent"] if (active and is_last) else (pal["accent2"] if active else (95, 118, 148))
            fill_ov = _clamp_color(pal["accent"], 240) if (active and is_last) else (pal["card"] if active else (18, 28, 48, 165))
            if active:
                _paste_glow(canvas, cx, sy + box_h // 2, 110, col, alpha=45 if not is_last else 75)
            _draw_glass_card(canvas, (cx - box_w // 2, sy, cx + box_w // 2, sy + box_h), 26, pal, outline_color=col, outline_width=4, fill_override=fill_ov)
            dd = ImageDraw.Draw(canvas)
            # Number badge on left
            nbx = cx - box_w // 2 + 54
            dd.ellipse([nbx - 28, sy + box_h // 2 - 28, nbx + 28, sy + box_h // 2 + 28], fill=_clamp_color(pal["bg1"] if (active and is_last) else col, 255))
            _draw_centered_text(dd, str(idx + 1), nbx, sy + box_h // 2 - 22, f_num, _clamp_color(pal["accent"] if (active and is_last) else pal["bg1"], 255))
            fg = pal["bg1"] if (active and is_last) else pal["text"]
            _draw_centered_text(dd, s, cx + 22, sy + box_h // 2 - 24, f_step, _clamp_color(fg, 255))
            if idx < n - 1:
                ay = sy + box_h + 6
                dd.line([(cx, ay), (cx, ay + gap - 20)], fill=_clamp_color(pal["accent2"] if active else pal["muted"], 220), width=7)
                dd.polygon([(cx - 16, ay + gap - 24), (cx + 16, ay + gap - 24), (cx, ay + gap - 2)], fill=_clamp_color(pal["accent2"] if active else pal["muted"], 240))
                # Traveling light pulse dot
                pulse_y = ay + int(((p * 2.4 + idx * 0.25) % 1.0) * (gap - 20))
                dd.ellipse([cx - 9, pulse_y - 9, cx + 9, pulse_y + 9], fill=(255, 255, 255, 240))
            sy += box_h + gap
        footer_y = sy + 24
    else:
        total_w = int(width * 0.88)
        gap = 46
        box_w = (total_w - gap * (n - 1)) // n
        box_h = 200
        sx = (width - total_w) // 2
        sy = int(height * 0.42)
        for idx, s in enumerate(steps):
            active = p >= (idx / n) * 0.72
            is_last = idx == n - 1
            col = pal["accent"] if (active and is_last) else (pal["accent2"] if active else (95, 118, 148))
            fill_ov = _clamp_color(pal["accent"], 240) if (active and is_last) else None
            _draw_glass_card(canvas, (sx, sy, sx + box_w, sy + box_h), 24, pal, outline_color=col, outline_width=4, fill_override=fill_ov)
            dd = ImageDraw.Draw(canvas)
            fg = pal["bg1"] if (active and is_last) else pal["text"]
            lines = _wrap_text(dd, s, f_step, box_w - 30)
            ty = sy + (box_h - len(lines) * 40) // 2
            for ln in lines:
                ty += _draw_centered_text(dd, ln, sx + box_w // 2, ty, f_step, _clamp_color(fg, 255)) + 6
            if idx < n - 1:
                ax = sx + box_w + 6
                ay = sy + box_h // 2
                dd.line([(ax, ay), (ax + gap - 18, ay)], fill=_clamp_color(pal["accent2"] if active else pal["muted"], 220), width=6)
                dd.polygon([(ax + gap - 20, ay - 13), (ax + gap - 20, ay + 13), (ax + gap - 2, ay)], fill=_clamp_color(pal["accent2"] if active else pal["muted"], 240))
            sx += box_w + gap
        footer_y = sy + box_h + 62

    if spec.get("caption"):
        _draw_caption_footer(canvas, ImageDraw.Draw(canvas), spec["caption"], pal, is_short, footer_y)
    return canvas


def _render_rule(width: int, height: int, spec: dict, pal: dict, p: float, base_grad: Image.Image, series_label: str) -> Image.Image:
    ep = _ease_out_back(min(1.0, p / 0.45))
    canvas = _make_background(width, height, pal, phase=p * 0.8, base_grad=base_grad, series_label=series_label)
    cx = width // 2
    is_short = height > width

    badge = (spec.get("badge") or "MEMORY RULE").upper()
    f_badge = _load_font(32 if is_short else 26, True)
    f_code = _load_font(126 if is_short else 104, True)
    f_pt = _load_font(44 if is_short else 36, True)

    top_y = int(height * (0.17 if is_short else 0.14))
    d = ImageDraw.Draw(canvas)
    _draw_pill(d, cx, top_y, badge, f_badge, pal["accent2"], pal["bg1"], pad_x=40, height=58)

    code_y = top_y + 92
    _paste_glow(canvas, cx, code_y + 90, 220, pal["accent"], alpha=90)
    card_w = int(width * (0.76 if is_short else 0.50))
    card_h = 180 if is_short else 150
    _draw_glass_card(canvas, (cx - card_w // 2, code_y, cx + card_w // 2, code_y + card_h), 36, pal, outline_color=pal["accent"], outline_width=5)
    dd = ImageDraw.Draw(canvas)
    slide = int((1.0 - min(1.0, ep)) * 28)
    _draw_centered_text(dd, spec.get("code", "RULE"), cx, code_y + (22 if is_short else 16) + slide, f_code, _clamp_color(pal["accent"], 255))

    points = spec.get("points") or []
    py = code_y + card_h + 72
    p_card_w = int(width * (0.84 if is_short else 0.68))
    p_card_h = 114 if is_short else 92
    for idx, pt in enumerate(points):
        sp = _ease_out_back(max(0.0, min(1.0, (p - 0.16 - idx * 0.13) / 0.28)))
        if sp <= 0.02:
            continue
        col = pal["accent"] if idx == 0 else (pal["accent2"] if idx == 1 else pal["accent3"])
        ox = int((1.0 - min(1.0, sp)) * 90)
        _draw_glass_card(canvas, (cx - p_card_w // 2 + ox, py, cx + p_card_w // 2 + ox, py + p_card_h), 24, pal, outline_color=col, outline_width=3)
        ddd = ImageDraw.Draw(canvas)
        ddd.ellipse([cx - p_card_w // 2 + ox + 28, py + p_card_h // 2 - 24, cx - p_card_w // 2 + ox + 76, py + p_card_h // 2 + 24], fill=_clamp_color(col, 255))
        _draw_centered_text(ddd, str(idx + 1), cx - p_card_w // 2 + ox + 52, py + p_card_h // 2 - 22, _load_font(34, True), pal["bg1"])
        ddd.text((cx - p_card_w // 2 + ox + 98, py + (p_card_h - 46) // 2), pt, font=f_pt, fill=_clamp_color(pal["text"], 255))
        py += p_card_h + 30
    return canvas


def _render_timeline(width: int, height: int, spec: dict, pal: dict, p: float, base_grad: Image.Image, series_label: str) -> Image.Image:
    ep = _ease_out_cubic(min(1.0, p / 0.72))
    canvas = _make_background(width, height, pal, phase=p * 0.7, base_grad=base_grad, series_label=series_label)
    cx = width // 2
    is_short = height > width
    d = ImageDraw.Draw(canvas)
    f_title = _load_font(56 if is_short else 44, True)
    y = int(height * (0.14 if is_short else 0.14))
    for ln in _wrap_text(d, (spec.get("title") or "TIMELINE").upper(), f_title, int(width * 0.86)):
        y += _draw_centered_text(d, ln, cx, y, f_title, _clamp_color(pal["text"], 255)) + 10

    events = spec.get("events") or []
    n = max(1, len(events))
    spine_x = int(width * 0.22) if is_short else int(width * 0.14)
    y0 = y + 72
    step_gap = 175 if is_short else 135
    total_len = step_gap * max(1, n - 1)
    d.line([(spine_x, y0), (spine_x, y0 + int(total_len * ep))], fill=_clamp_color(pal["accent2"], 255), width=8)
    f_yr = _load_font(36 if is_short else 30, True)
    f_ev = _load_font(40 if is_short else 34, True)
    for idx, ev in enumerate(events):
        ey = y0 + idx * step_gap
        show = ep >= (idx / max(1, n)) * 0.82
        if not show:
            continue
        col = pal["accent"] if idx == n - 1 else pal["accent2"]
        d.ellipse([spine_x - 20, ey - 20, spine_x + 20, ey + 20], fill=_clamp_color(col, 255), outline=(255, 255, 255, 255), width=4)
        cw = int(width * (0.64 if is_short else 0.72))
        _draw_glass_card(canvas, (spine_x + 48, ey - 54, spine_x + 48 + cw, ey + 54), 22, pal, outline_color=col, outline_width=3)
        dd = ImageDraw.Draw(canvas)
        dd.text((spine_x + 78, ey - 40), str(ev.get("year", "")), font=f_yr, fill=_clamp_color(col, 255))
        dd.text((spine_x + 78, ey + 2), ev.get("label", ""), font=f_ev, fill=_clamp_color(pal["text"], 255))
        d = dd
    return canvas


def _render_orbit(width: int, height: int, spec: dict, pal: dict, p: float, base_grad: Image.Image, series_label: str) -> Image.Image:
    canvas = _make_background(width, height, pal, phase=p * 0.85, base_grad=base_grad, series_label=series_label)
    cx = width // 2
    is_short = height > width
    d = ImageDraw.Draw(canvas)
    f_title = _load_font(56 if is_short else 44, True)
    y = int(height * (0.14 if is_short else 0.12))
    for ln in _wrap_text(d, (spec.get("title") or "SYSTEM").upper(), f_title, int(width * 0.86)):
        y += _draw_centered_text(d, ln, cx, y, f_title, _clamp_color(pal["text"], 255)) + 10

    oc_y = int(height * (0.50 if is_short else 0.54))
    orbit_r = 310 if is_short else 255
    _paste_glow(canvas, cx, oc_y, 200, pal["accent"], alpha=110)
    dd = ImageDraw.Draw(canvas)
    dd.ellipse([cx - orbit_r, oc_y - orbit_r, cx + orbit_r, oc_y + orbit_r], outline=_clamp_color(pal["accent2"], 160), width=4)
    dd.ellipse([cx - orbit_r - 58, oc_y - orbit_r - 58, cx + orbit_r + 58, oc_y + orbit_r + 58], outline=_clamp_color(pal["accent3"], 95), width=2)
    core_r = 104 if is_short else 88
    dd.ellipse([cx - core_r, oc_y - core_r, cx + core_r, oc_y + core_r], fill=_clamp_color(pal["accent"], 255), outline=(255, 255, 255, 250), width=5)
    _draw_centered_text(dd, spec.get("center", "CORE"), cx, oc_y - 22, _load_font(36 if is_short else 30, True), pal["bg1"])

    nodes = spec.get("nodes") or ["A", "B", "C", "D"]
    f_nd = _load_font(30 if is_short else 26, True)
    for idx, label in enumerate(nodes):
        ang = p * 1.15 * math.pi + idx * (2 * math.pi / len(nodes)) - math.pi / 2
        nx = int(cx + orbit_r * math.cos(ang))
        ny = int(oc_y + orbit_r * math.sin(ang))
        col = pal["accent2"] if idx % 2 == 0 else pal["accent3"]
        _draw_pill(dd, nx, ny - 28, label, f_nd, col, pal["bg1"], pad_x=28, height=56)

    if spec.get("caption"):
        _draw_caption_footer(canvas, dd, spec["caption"], pal, is_short, oc_y + orbit_r + 110)
    return canvas


def _render_diagram(width: int, height: int, spec: dict, pal: dict, p: float, base_grad: Image.Image, series_label: str) -> Image.Image:
    canvas = _make_background(width, height, pal, phase=p * 0.85, base_grad=base_grad, series_label=series_label)
    cx = width // 2
    is_short = height > width
    d = ImageDraw.Draw(canvas)
    f_title = _load_font(56 if is_short else 44, True)
    y = int(height * (0.14 if is_short else 0.13))
    for ln in _wrap_text(d, (spec.get("title") or "HOW IT WORKS").upper(), f_title, int(width * 0.86)):
        y += _draw_centered_text(d, ln, cx, y, f_title, _clamp_color(pal["text"], 255)) + 10

    diag_y = int(height * (0.47 if is_short else 0.50))
    diag_sz = 560 if is_short else 420
    _draw_vector_illustration(canvas, spec.get("kind", "atom"), cx, diag_y, diag_sz, pal, p, labels=spec.get("labels"))
    if spec.get("caption"):
        _draw_caption_footer(canvas, ImageDraw.Draw(canvas), spec["caption"], pal, is_short, diag_y + int(diag_sz * 0.68))
    return canvas


def _render_takeaway(width: int, height: int, spec: dict, pal: dict, p: float, base_grad: Image.Image, series_label: str) -> Image.Image:
    canvas = _make_background(width, height, pal, phase=p * 0.8, base_grad=base_grad, series_label=series_label)
    cx = width // 2
    is_short = height > width
    d = ImageDraw.Draw(canvas)
    badge = (spec.get("badge") or "QUICK RECAP").upper()
    top_y = int(height * (0.18 if is_short else 0.16))
    _draw_pill(d, cx, top_y, badge, _load_font(32 if is_short else 26, True), pal["accent"], pal["bg1"], pad_x=40, height=58)

    f_title = _load_font(62 if is_short else 52, True)
    ty = top_y + 92
    for ln in _wrap_text(d, spec.get("title", "KEY TAKEAWAY"), f_title, int(width * 0.86)):
        ty += _draw_centered_text(d, ln, cx, ty, f_title, _clamp_color(pal["text"], 255)) + 12

    pts = spec.get("points") or []
    card_w = int(width * (0.84 if is_short else 0.68))
    py = ty + 48
    f_pt = _load_font(42 if is_short else 34, True)
    for idx, pt in enumerate(pts):
        sp = _ease_out_cubic(max(0.0, min(1.0, (p - idx * 0.12) / 0.35)))
        if sp <= 0.02:
            continue
        col = pal["accent2"] if idx % 2 == 0 else pal["accent"]
        _draw_glass_card(canvas, (cx - card_w // 2, py, cx + card_w // 2, py + 108), 24, pal, outline_color=col, outline_width=3)
        dd = ImageDraw.Draw(canvas)
        dd.ellipse([cx - card_w // 2 + 28, py + 32, cx - card_w // 2 + 72, py + 76], fill=_clamp_color(col, 255))
        # Crisp vector checkmark (avoids missing glyph boxes across Windows/Linux fonts)
        ccx, ccy = cx - card_w // 2 + 50, py + 54
        dd.line([(ccx - 10, ccy + 1), (ccx - 3, ccy + 9), (ccx + 11, ccy - 8)], fill=pal["bg1"], width=5)
        dd.text((cx - card_w // 2 + 94, py + 30), pt, font=f_pt, fill=_clamp_color(pal["text"], 255))
        py += 132

    if spec.get("cta"):
        _draw_caption_footer(canvas, ImageDraw.Draw(canvas), spec["cta"], pal, is_short, py + 30)
    return canvas


def render_motion_clip(
    spec: dict,
    duration: float,
    width: int,
    height: int,
    out_mp4: Path,
    ffmpeg_bin: str,
    category: str = "",
    fps: int = 24,
    series_label: str = "",
) -> Path | None:
    """Render a vibrant, colorful animated H.264 MP4 segment from a motion spec."""
    seg_dur = max(1.5, float(duration))
    vtype = (spec.get("type") or "").strip().lower()

    if vtype == "render3d":
        return render_3d_scene(
            spec=spec,
            duration=seg_dur,
            width=width,
            height=height,
            out_mp4=out_mp4,
            ffmpeg_bin=ffmpeg_bin,
            category=category,
            series_label=spec.get("series_label") or series_label,
        )

    if vtype == "ai_image":
        return render_ai_ken_burns(spec.get("prompt", ""), seg_dur, width, height, out_mp4, ffmpeg_bin)

    pal = _pick_palette(spec.get("palette") or category)
    renderer = {
        "hero": _render_hero,
        "title": _render_hero,
        "stat": _render_stat,
        "bars": _render_bars,
        "compare": _render_compare,
        "flow": _render_flow,
        "rule": _render_rule,
        "timeline": _render_timeline,
        "orbit": _render_orbit,
        "scale": _render_orbit,
        "diagram": _render_diagram,
        "takeaway": _render_takeaway,
    }.get(vtype)
    if renderer is None:
        return None

    base_grad = _build_base_gradient(width, height, pal)
    total_frames = max(12, int(round(seg_dur * fps)))
    label = spec.get("series_label") or series_label

    cmd = [
        ffmpeg_bin,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{width}x{height}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(fps),
        "-i",
        "-",
        "-an",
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
        str(out_mp4),
    ]
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert proc.stdin is not None
    try:
        for i in range(total_frames):
            p = i / max(1, total_frames - 1)
            frame_rgba = renderer(width, height, spec, pal, p, base_grad, label)
            proc.stdin.write(frame_rgba.convert("RGB").tobytes())
        proc.stdin.close()
        rc = proc.wait(timeout=180)
        if rc != 0 or not out_mp4.exists():
            return None
        return out_mp4
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
        return None


def auto_build_visual_spec(text: str, idx: int, total: int, topic: dict) -> dict:
    """Auto-generate a photorealistic 3D cinematic scene prompt matched to the spoken sentence."""
    title = topic.get("title", "Scientific Visualization").split("|")[0].strip()
    cat = (topic.get("format_mode") or topic.get("category") or "science").lower()
    terms = topic.get("exam_terms") or []
    clean = (text or "").strip()

    if "scale" in cat or "space" in cat or "cosmic" in cat or "gravity" in title.lower():
        style_suffix = "photorealistic 3D deep space render, glowing planets and stars receding in perspective, dramatic volumetric rim lighting, unreal engine 5, octane render, ultra crisp"
    elif "bio" in cat or "cell" in title.lower() or "heart" in title.lower() or "mendel" in title.lower() or "dna" in title.lower():
        style_suffix = "photorealistic 3D microscopic biology visualization, glowing translucent blue and crimson rim lighting, floating bioluminescent bokeh particles, octane render, scientific macro photography"
    elif "hist" in cat or "india" in cat or "rome" in title.lower() or "ancient" in title.lower():
        style_suffix = "cinematic photorealistic 3D historical reconstruction, golden hour volumetric rays, ultra detailed textures, dramatic depth of field, movie still"
    elif "aviat" in cat or "plane" in title.lower() or "flight" in title.lower() or "wing" in title.lower():
        style_suffix = "photorealistic 3D aerospace engineering cutaway render, sleek glowing blue airflow streamlines, high altitude clouds, dramatic lighting, octane render"
    else:
        style_suffix = "photorealistic 3D scientific educational render, vibrant glowing cyan amber and violet rim lighting, clean high-contrast composition, unreal engine 5, octane render"

    badge = (topic.get("class_level") or topic.get("category") or "KEY CONCEPT").upper()
    label = terms[idx % len(terms)] if terms else (" ".join(clean.split()[:4]).strip(".,!?:;-"))
    camera_moves = ("push_in", "pan_right", "pull_out", "pan_left")
    return {
        "type": "render3d",
        "prompt": f"{clean[:130]}, about {title}, {style_suffix}, no text, no words, no watermark",
        "badge": badge if idx == 0 else "",
        "label": label[:34] if idx < total - 1 else "",
        "camera": camera_moves[idx % len(camera_moves)],
        "seed": abs(hash(f"{topic.get('id', 'x')}_{idx}_{clean[:20]}")) % 99999,
    }


def _fetch_ai_image(prompt: str, width: int, height: int, out_png: Path, seed: int | None = None) -> bool:
    if not prompt.strip():
        return False
    # Generate at balanced resolution for fast reliable Pollinations response, then upscale cleanly in FFmpeg
    gen_w, gen_h = (768, 1344) if height > width else (1280, 720)
    encoded = urllib.parse.quote(f"{prompt}, ultra sharp, no text, no letters, no watermark")
    sd = seed if seed is not None else (abs(hash(prompt)) % 99999)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={gen_w}&height={gen_h}&nologo=true&seed={sd}"
    headers = {"User-Agent": "Mozilla/5.0 (compatible; EduZonrBot/1.0)"}
    for attempt in range(2):
        try:
            resp = requests.get(url, headers=headers, timeout=45)
            if resp.status_code == 200 and len(resp.content) > 15_000:
                out_png.write_bytes(resp.content)
                return True
        except Exception:
            if attempt == 0:
                continue
    return False


def _add_minimal_3d_overlay(img_path: Path, width: int, height: int, spec: dict, series_label: str = "") -> Path:
    """Composite crisp, ultra-minimal 3D-diagram callout pill (no walls of text / no subtitles)."""
    raw = Image.open(img_path).convert("RGBA")
    # Crop bottom 7% so any generator corner badge is completely removed cleanly
    rw, rh = raw.size
    cropped = raw.crop((0, 0, rw, int(rh * 0.93)))
    img = cropped.resize((width, height), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    is_short = height > width

    # Subtle top & bottom dark vignette scrim so floating labels pop cleanly
    scrim_h = int(height * 0.14)
    for y in range(scrim_h):
        a = int(120 * (1.0 - y / max(1, scrim_h)))
        d.line([(0, y), (width, y)], fill=(6, 10, 22, a))
    for y in range(height - scrim_h, height):
        a = int(110 * ((y - (height - scrim_h)) / max(1, scrim_h)))
        d.line([(0, y), (width, y)], fill=(6, 10, 22, a))

    # Optional crisp top brand/series chip
    if series_label:
        f_hdr = _load_font(26 if is_short else 22, True)
        txt = series_label.upper()[:34]
        bb = d.textbbox((0, 0), txt, font=f_hdr)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        ph, pw = (48 if is_short else 42), tw + 54
        px0 = width // 2 - pw // 2
        py0 = 64 if is_short else 32
        d.rounded_rectangle([px0, py0, px0 + pw, py0 + ph], radius=ph // 2, fill=(10, 18, 38, 175), outline=(56, 232, 255, 200), width=2)
        d.ellipse([px0 + 18, py0 + ph // 2 - 5, px0 + 28, py0 + ph // 2 + 5], fill=(255, 210, 63, 255))
        d.text((px0 + 36, py0 + (ph - th) // 2 - 2), txt, font=f_hdr, fill=(255, 255, 255, 248))

    # Optional minimal 3D callout label pill (like reference diagram labels)
    lbl = (spec.get("label") or "").strip()
    if lbl:
        f_lbl = _load_font(38 if is_short else 30, True)
        bb = d.textbbox((0, 0), lbl.upper(), font=f_lbl)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        ph, pw = (66 if is_short else 54), tw + 64
        px0 = width // 2 - pw // 2
        py0 = int(height * (0.80 if is_short else 0.84))
        d.rounded_rectangle([px0, py0, px0 + pw, py0 + ph], radius=ph // 2, fill=(8, 16, 36, 195), outline=(255, 210, 63, 235), width=3)
        d.text((px0 + 32, py0 + (ph - th) // 2 - 3), lbl.upper(), font=f_lbl, fill=(255, 230, 128, 255))

    # Optional bold hero title on opening scene
    hero_badge = (spec.get("badge") or "").strip()
    if hero_badge:
        f_b = _load_font(30 if is_short else 24, True)
        bb = d.textbbox((0, 0), hero_badge.upper(), font=f_b)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        ph, pw = (50 if is_short else 42), tw + 48
        px0 = width // 2 - pw // 2
        py0 = 128 if is_short else 86
        d.rounded_rectangle([px0, py0, px0 + pw, py0 + ph], radius=ph // 2, fill=(0, 224, 184, 235))
        d.text((px0 + 24, py0 + (ph - th) // 2 - 2), hero_badge.upper(), font=f_b, fill=(10, 22, 42, 255))

    out_png = img_path.with_name(img_path.stem + "_styled.png")
    img.alpha_composite(overlay)
    img.convert("RGB").save(out_png, quality=95)
    return out_png


def _try_fal_ai_video(prompt: str, duration: float, width: int, height: int, out_mp4: Path, ffmpeg_bin: str) -> Path | None:
    """Optional True Moving 3D AI Video hook (auto-activates when FAL_KEY is set in .env / GitHub Secrets)."""
    fal_key = os.getenv("FAL_KEY", "").strip()
    if not fal_key or not prompt.strip():
        return None
    aspect = "9:16" if height > width else "16:9"
    try:
        resp = requests.post(
            "https://fal.run/fal-ai/kling-video/v1.6/standard/text-to-video",
            headers={"Authorization": f"Key {fal_key}", "Content-Type": "application/json"},
            json={"prompt": prompt[:400], "duration": "5", "aspect_ratio": aspect},
            timeout=180,
        )
        if resp.status_code != 200:
            return None
        vid_url = (resp.json().get("video") or {}).get("url")
        if not vid_url:
            return None
        raw_mp4 = out_mp4.with_suffix(".fal.mp4")
        vbytes = requests.get(vid_url, timeout=90)
        if vbytes.status_code != 200 or len(vbytes.content) < 50_000:
            return None
        raw_mp4.write_bytes(vbytes.content)
        cmd = [
            ffmpeg_bin, "-y", "-stream_loop", "-1", "-i", str(raw_mp4),
            "-t", f"{duration:.2f}", "-an",
            "-vf", f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1",
            "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return out_mp4 if out_mp4.exists() else None
    except Exception:
        return None


def render_3d_scene(
    spec: dict,
    duration: float,
    width: int,
    height: int,
    out_mp4: Path,
    ffmpeg_bin: str,
    category: str = "",
    series_label: str = "",
) -> Path | None:
    """Render a photorealistic 3D scene (auto-uses True AI Video if FAL_KEY set, else free Hybrid 3D render)."""
    prompt = spec.get("prompt", "")
    ai_vid = _try_fal_ai_video(prompt, duration, width, height, out_mp4, ffmpeg_bin)
    if ai_vid is not None:
        return ai_vid
    raw_png = out_mp4.with_suffix(".raw.png")
    seed = spec.get("seed")
    if not _fetch_ai_image(prompt, width, height, raw_png, seed=seed):
        return None

    styled_png = _add_minimal_3d_overlay(raw_png, width, height, spec, series_label=series_label)
    frames = max(30, int(round(duration * 30)))
    cam = (spec.get("camera") or "push_in").strip().lower()
    if cam == "pull_out":
        zp = f"zoompan=z='max(1.16-0.0009*on,1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps=30"
    elif cam == "pan_right":
        zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*on/{max(1, frames)}':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps=30"
    elif cam == "pan_left":
        zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*(1-on/{max(1, frames)})':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps=30"
    else:
        zp = f"zoompan=z='min(1.0+0.0009*on,1.16)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps=30"

    vf = (
        f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
        f"crop={width * 2}:{height * 2},"
        f"{zp},eq=contrast=1.06:saturation=1.10:brightness=0.01,setsar=1"
    )
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(styled_png),
        "-t",
        f"{duration:.2f}",
        "-vf",
        vf,
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "19",
        "-pix_fmt",
        "yuv420p",
        str(out_mp4),
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return out_mp4 if out_mp4.exists() else None
    except Exception:
        return None


def render_ai_ken_burns(
    prompt: str,
    duration: float,
    width: int,
    height: int,
    out_mp4: Path,
    ffmpeg_bin: str,
) -> Path | None:
    img_path = out_mp4.with_suffix(".png")
    if not _fetch_ai_image(prompt, width, height, img_path):
        return None
    frames = max(30, int(round(duration * 30)))
    vf = (
        f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
        f"crop={width * 2}:{height * 2},"
        f"zoompan=z='min(zoom+0.0012,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps=30,"
        "setsar=1,fade=t=in:st=0:d=0.22"
    )
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(img_path),
        "-t",
        f"{duration:.2f}",
        "-vf",
        vf,
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        str(out_mp4),
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return out_mp4 if out_mp4.exists() else None
    except Exception:
        return None
