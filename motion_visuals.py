"""Animated 30fps motion-graphics & AI Ken Burns visual generator for YouTube Shorts/Longs.

Supports per-sentence animated visual specs inside topic JSON (`"visuals"` list):
- {"type": "stat", "value": 99, "prefix": "₹", "suffix": "9", "label": "...", "sub": "..."}
- {"type": "bars", "title": "...", "items": [{"label": "Small", "value": 150, "display": "₹150"}, ...], "highlight": 2}
- {"type": "rule", "badge": "MEMORY RULE", "code": "A-D-L", "points": ["Anchor", "Decoy", "Large Wins"]}
- {"type": "flow", "title": "...", "steps": ["Anchor", "Decoy", "Choice", "Profit"]}
- {"type": "ai_image", "prompt": "..."}  (Gemini Imagen if GEMINI_API_KEY set, else Pollinations.ai, + Ken Burns)

Uses Pillow + FFmpeg so animations render reliably locally AND on GitHub Actions Linux runners.
"""

from __future__ import annotations

import math
import os
import subprocess
import urllib.parse
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES_BOLD = [
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\seguisb.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]

FONT_CANDIDATES_REG = [
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]

PALETTES = {
    # Exact 3 EduZonr visual-effect formats modeled on the user's 3 reference Shorts:
    # 1. scale_mystery     -> gzE8G3xYsQc (Cosmic purple/electric-blue starfield & nebula glow)
    "scale_mystery": {"name": "scale_mystery", "bg1": (12, 8, 36), "bg2": (36, 18, 78), "accent": (255, 198, 56), "accent2": (84, 216, 255), "text": (250, 250, 255), "muted": (196, 186, 232)},
    # 2. analogy_explainer -> XoTQtnYWOlQ (Vibrant blue-violet 3D bio/science orbs & soft glow)
    "analogy_explainer": {"name": "analogy_explainer", "bg1": (8, 22, 48), "bg2": (24, 34, 92), "accent": (0, 230, 196), "accent2": (182, 132, 255), "text": (248, 252, 255), "muted": (184, 208, 236)},
    # 3. exam_sprint       -> 5XSpVgZzfmI (High-contrast emerald/gold educational blueprint diagrams)
    "exam_sprint": {"name": "exam_sprint", "bg1": (6, 20, 30), "bg2": (10, 44, 54), "accent": (255, 208, 56), "accent2": (0, 224, 164), "text": (250, 252, 255), "muted": (182, 214, 220)},
    "business": {"name": "business", "bg1": (10, 18, 34), "bg2": (18, 34, 62), "accent": (255, 196, 46), "accent2": (0, 212, 170), "text": (250, 250, 255), "muted": (175, 192, 218)},
    "psychology": {"name": "psychology", "bg1": (20, 12, 36), "bg2": (38, 22, 66), "accent": (194, 130, 255), "accent2": (255, 184, 68), "text": (250, 248, 255), "muted": (188, 176, 216)},
    "aviation": {"name": "aviation", "bg1": (8, 20, 38), "bg2": (16, 44, 78), "accent": (88, 196, 255), "accent2": (255, 204, 64), "text": (246, 250, 255), "muted": (172, 198, 224)},
    "default": {"name": "exam_sprint", "bg1": (6, 20, 30), "bg2": (10, 44, 54), "accent": (255, 208, 56), "accent2": (0, 224, 164), "text": (250, 252, 255), "muted": (182, 214, 220)},
}


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REG
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _pick_palette(category: str = "") -> dict:
    c = category.strip().lower()
    if c in PALETTES:
        return PALETTES[c]
    if any(k in c for k in ("scale", "cosmic", "space", "mystery")):
        return PALETTES["scale_mystery"]
    if any(k in c for k in ("analogy", "cell", "bio", "explainer")):
        return PALETTES["analogy_explainer"]
    if any(k in c for k in ("exam", "sprint", "diagram", "revision")):
        return PALETTES["exam_sprint"]
    if any(k in c for k in ("biz", "business", "money", "finance")):
        return PALETTES["business"]
    if any(k in c for k in ("psych", "mind", "behavior")):
        return PALETTES["psychology"]
    if "aviation" in c:
        return PALETTES["aviation"]
    return PALETTES["default"]


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _make_background(width: int, height: int, pal: dict, phase: float = 0.0) -> Image.Image:
    """Create theme-specific animated VFX backdrop matching EduZonr's 3 reference formats."""
    img = Image.new("RGB", (width, height), pal["bg1"])
    draw = ImageDraw.Draw(img)
    steps = 36
    b1, b2 = pal["bg1"], pal["bg2"]
    for i in range(steps):
        y0 = int(i * height / steps)
        y1 = int((i + 1) * height / steps) + 1
        frac = i / max(steps - 1, 1)
        color = (
            int(b1[0] + (b2[0] - b1[0]) * frac),
            int(b1[1] + (b2[1] - b1[1]) * frac),
            int(b1[2] + (b2[2] - b1[2]) * frac),
        )
        draw.rectangle([(0, y0), (width, y1)], fill=color)

    mode = pal.get("name", "exam_sprint")
    if mode == "scale_mystery":
        # Cosmic twinkling starfield + drifting nebula rings (gzE8G3xYsQc style)
        for k in range(52):
            sx = int(((k * 197 + phase * 48 * (1 + k % 3)) % width))
            sy = int(((k * 313 + (k % 5) * 29) % height))
            tw = 0.5 + 0.5 * math.sin(phase * 2 * math.pi * (1 + k % 3) + k)
            r = 2 + int(tw * (3 if k % 7 == 0 else 2))
            scol = pal["accent"] if k % 9 == 0 else (pal["accent2"] if k % 5 == 0 else (238, 240, 255))
            draw.ellipse([sx - r, sy - r, sx + r, sy + r], fill=scol)
        for ri, mult in enumerate((0.22, 0.34, 0.46)):
            r = int(min(width, height) * (mult + 0.015 * math.sin(phase * 2 * math.pi + ri)))
            cx, cy = int(width * 0.5), int(height * 0.42)
            ocol = (min(255, b2[0] + 46), min(255, b2[1] + 28), min(255, b2[2] + 74))
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=ocol, width=2)
    elif mode == "analogy_explainer":
        # Floating translucent scientific bokeh/cell orbs + soft rings (XoTQtnYWOlQ style)
        for k in range(18):
            ox = int(((k * 239 + math.sin(phase * 2 * math.pi + k) * 34) % width))
            oy = int(((k * 347 - phase * 90 * (0.6 + (k % 3) * 0.25)) % height))
            r = 22 + (k % 4) * 16
            ring_col = pal["accent"] if k % 2 == 0 else pal["accent2"]
            draw.ellipse([ox - r, oy - r, ox + r, oy + r], outline=ring_col, width=2)
            if k % 3 == 0:
                ir = max(6, r // 3)
                draw.ellipse([ox - ir, oy - ir, ox + ir, oy + ir], fill=(min(255, b2[0] + 34), min(255, b2[1] + 48), min(255, b2[2] + 62)))
        cx, cy = int(width * 0.84), int(height * 0.20)
        r = int(min(width, height) * (0.24 + 0.02 * math.sin(phase * 2 * math.pi)))
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=pal["accent"], width=3)
    else:
        # High-contrast animated educational blueprint grid + corner reticles (5XSpVgZzfmI style)
        grid_gap = max(72, width // 12)
        offset = int((phase * grid_gap * 0.6) % grid_gap)
        line_col = (min(255, b2[0] + 18), min(255, b2[1] + 24), min(255, b2[2] + 28))
        for x in range(-grid_gap, width + grid_gap, grid_gap):
            draw.line([(x + offset, 0), (x + offset, height)], fill=line_col, width=1)
        for y in range(0, height, grid_gap):
            draw.line([(0, y), (width, y)], fill=line_col, width=1)
        # Subtle pulsing corner target brackets
        pad, arm = 48, 54
        bc = pal["accent2"]
        for (px, py, dx, dy) in (
            (pad, pad + 70, 1, 1),
            (width - pad, pad + 70, -1, 1),
            (pad, height - pad - 120, 1, -1),
            (width - pad, height - pad - 120, -1, -1),
        ):
            draw.line([(px, py), (px + dx * arm, py)], fill=bc, width=4)
            draw.line([(px, py), (px, py + dy * arm)], fill=bc, width=4)
        r = int(min(width, height) * (0.24 + 0.015 * math.sin(phase * 2 * math.pi)))
        cx, cy = int(width * 0.85), int(height * 0.22)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=pal["accent"], width=2)
    return img


def _draw_centered_text(draw: ImageDraw.ImageDraw, text: str, cx: int, y: int, font, fill) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((cx - tw // 2, y), text, font=font, fill=fill)
    return th


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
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


def _render_stat_frame(width: int, height: int, spec: dict, pal: dict, p: float) -> Image.Image:
    ep = _ease_out_cubic(min(1.0, p / 0.55))
    img = _make_background(width, height, pal, phase=p * 0.6)
    draw = ImageDraw.Draw(img)
    cx = width // 2
    is_short = height > width

    badge = spec.get("badge", "KEY NUMBER").upper()
    f_badge = _load_font(34 if is_short else 28, True)
    f_val = _load_font(156 if is_short else 136, True)
    f_lbl = _load_font(54 if is_short else 44, True)
    f_sub = _load_font(36 if is_short else 30, False)

    top_y = int(height * (0.28 if is_short else 0.20))
    # Badge pill
    bw = draw.textbbox((0, 0), badge, font=f_badge)[2] + 64
    draw.rounded_rectangle([cx - bw // 2, top_y, cx + bw // 2, top_y + 62], radius=31, fill=pal["accent"])
    _draw_centered_text(draw, badge, cx, top_y + 12, f_badge, pal["bg1"])

    # Animated counter
    target = float(spec.get("value", 100))
    cur_val = target * ep
    if spec.get("decimals", 0) > 0:
        num_str = f"{cur_val:.{spec['decimals']}f}"
    else:
        num_str = f"{int(round(cur_val)):,}"
    display = f"{spec.get('prefix', '')}{num_str}{spec.get('suffix', '')}"
    val_y = top_y + 115
    _draw_centered_text(draw, display, cx, val_y, f_val, pal["accent"])

    # Animated progress bar
    bar_w = int(width * (0.72 if is_short else 0.56))
    bar_h = 24
    bar_x = cx - bar_w // 2
    bar_y = val_y + (205 if is_short else 175)
    draw.rounded_rectangle([bar_x, bar_y, bar_x + bar_w, bar_y + bar_h], radius=12, fill=(38, 54, 82))
    fill_pct = float(spec.get("fill", 0.85)) * ep
    draw.rounded_rectangle([bar_x, bar_y, bar_x + max(18, int(bar_w * fill_pct)), bar_y + bar_h], radius=12, fill=pal["accent2"])

    # Label & subtitle
    lbl_y = bar_y + 58
    for line in _wrap_text(draw, spec.get("label", ""), f_lbl, int(width * 0.82)):
        lbl_y += _draw_centered_text(draw, line, cx, lbl_y, f_lbl, pal["text"]) + 12
    if spec.get("sub"):
        sub_y = lbl_y + 16
        for line in _wrap_text(draw, spec["sub"], f_sub, int(width * 0.78)):
            sub_y += _draw_centered_text(draw, line, cx, sub_y, f_sub, pal["muted"]) + 8
    return img


def _render_bars_frame(width: int, height: int, spec: dict, pal: dict, p: float) -> Image.Image:
    ep = _ease_out_cubic(min(1.0, p / 0.55))
    img = _make_background(width, height, pal, phase=p * 0.5)
    draw = ImageDraw.Draw(img)
    cx = width // 2
    is_short = height > width

    f_title = _load_font(56 if is_short else 44, True)
    f_lbl = _load_font(38 if is_short else 30, True)
    f_val = _load_font(42 if is_short else 34, True)

    y = int(height * (0.20 if is_short else 0.14))
    for line in _wrap_text(draw, spec.get("title", "COMPARISON"), f_title, int(width * 0.84)):
        y += _draw_centered_text(draw, line, cx, y, f_title, pal["text"]) + 10

    items = spec.get("items") or []
    highlight = spec.get("highlight", len(items) - 1)
    max_val = max((float(i.get("value", 1)) for i in items), default=1.0)

    chart_x0 = int(width * 0.14)
    chart_x1 = int(width * 0.86)
    chart_w = chart_x1 - chart_x0
    chart_y0 = y + (80 if is_short else 55)
    chart_y1 = int(height * (0.68 if is_short else 0.76))
    chart_h = chart_y1 - chart_y0

    draw.line([(chart_x0, chart_y1), (chart_x1, chart_y1)], fill=pal["muted"], width=4)

    n = max(1, len(items))
    slot_w = chart_w / n
    bar_w = int(slot_w * 0.62)

    for idx, item in enumerate(items):
        val = float(item.get("value", 0))
        bar_h = int((val / max_val) * (chart_h - 80) * ep)
        bx0 = int(chart_x0 + idx * slot_w + (slot_w - bar_w) / 2)
        bx1 = bx0 + bar_w
        by0 = chart_y1 - max(10, bar_h)
        is_hi = idx == highlight
        color = pal["accent"] if is_hi else pal["accent2"]
        draw.rounded_rectangle([bx0, by0, bx1, chart_y1], radius=16, fill=color)
        if is_hi:
            draw.rounded_rectangle([bx0 - 4, by0 - 4, bx1 + 4, chart_y1], radius=18, outline=(255, 255, 255), width=3)

        disp = item.get("display", str(item.get("value", "")))
        _draw_centered_text(draw, disp, (bx0 + bx1) // 2, by0 - 58, f_val, color)
        _draw_centered_text(draw, item.get("label", ""), (bx0 + bx1) // 2, chart_y1 + 22, f_lbl, pal["text"])

    if spec.get("caption"):
        f_cap = _load_font(36 if is_short else 28, False)
        _draw_centered_text(draw, spec["caption"], cx, chart_y1 + 92, f_cap, pal["muted"])
    return img


def _render_rule_frame(width: int, height: int, spec: dict, pal: dict, p: float) -> Image.Image:
    ep = _ease_out_cubic(min(1.0, p / 0.45))
    img = _make_background(width, height, pal, phase=p * 0.6)
    draw = ImageDraw.Draw(img)
    cx = width // 2
    is_short = height > width

    f_badge = _load_font(34 if is_short else 26, True)
    f_code = _load_font(124 if is_short else 108, True)
    f_pt = _load_font(46 if is_short else 38, True)

    badge = spec.get("badge", "MEMORY TRICK").upper()
    top_y = int(height * (0.24 if is_short else 0.16))
    bw = draw.textbbox((0, 0), badge, font=f_badge)[2] + 64
    draw.rounded_rectangle([cx - bw // 2, top_y, cx + bw // 2, top_y + 62], radius=31, fill=pal["accent2"])
    _draw_centered_text(draw, badge, cx, top_y + 12, f_badge, pal["bg1"])

    code_y = top_y + 98
    slide = int((1.0 - ep) * 40)
    _draw_centered_text(draw, spec.get("code", "RULE"), cx, code_y + slide, f_code, pal["accent"])

    line_w = int(width * 0.56 * ep)
    ly = code_y + (165 if is_short else 140)
    draw.rectangle([cx - line_w // 2, ly, cx + line_w // 2, ly + 8], fill=pal["accent"])

    points = spec.get("points") or []
    py = ly + 56
    for idx, pt in enumerate(points):
        step_p = _ease_out_cubic((p - 0.18 - idx * 0.14) / 0.28)
        if step_p <= 0.01:
            continue
        card_w = int(width * (0.78 if is_short else 0.62))
        card_h = 92 if is_short else 78
        x0 = cx - card_w // 2 + int((1.0 - step_p) * 90)
        draw.rounded_rectangle([x0, py, x0 + card_w, py + card_h], radius=22, fill=(24, 38, 66), outline=pal["accent"], width=3)
        draw.text((x0 + 36, py + (18 if is_short else 15)), f"{idx + 1}. {pt}", font=f_pt, fill=pal["text"])
        py += card_h + 24
    return img


def _render_flow_frame(width: int, height: int, spec: dict, pal: dict, p: float) -> Image.Image:
    img = _make_background(width, height, pal, phase=p * 0.55)
    draw = ImageDraw.Draw(img)
    cx = width // 2
    is_short = height > width

    f_title = _load_font(54 if is_short else 42, True)
    f_step = _load_font(44 if is_short else 34, True)

    y = int(height * (0.20 if is_short else 0.14))
    for line in _wrap_text(draw, spec.get("title", "HOW IT WORKS"), f_title, int(width * 0.84)):
        y += _draw_centered_text(draw, line, cx, y, f_title, pal["text"]) + 12

    steps = spec.get("steps") or []
    n = max(1, len(steps))
    if is_short:
        box_w = int(width * 0.72)
        box_h = 112
        gap = 58
        sy = y + 58
        for idx, s in enumerate(steps):
            active = p >= (idx / n) * 0.75
            bg = pal["accent"] if active and idx == n - 1 else ((30, 56, 92) if active else (20, 30, 48))
            fg = pal["bg1"] if active and idx == n - 1 else pal["text"]
            border = pal["accent"] if active else (58, 76, 104)
            draw.rounded_rectangle([cx - box_w // 2, sy, cx + box_w // 2, sy + box_h], radius=24, fill=bg, outline=border, width=4)
            _draw_centered_text(draw, s, cx, sy + 30, f_step, fg)
            if idx < n - 1:
                ay = sy + box_h + 6
                draw.line([(cx, ay), (cx, ay + gap - 18)], fill=pal["accent2"] if active else pal["muted"], width=6)
                draw.polygon([(cx - 14, ay + gap - 22), (cx + 14, ay + gap - 22), (cx, ay + gap - 4)], fill=pal["accent2"] if active else pal["muted"])
            sy += box_h + gap
    else:
        total_w = int(width * 0.84)
        gap = 42
        box_w = (total_w - gap * (n - 1)) // n
        box_h = 160
        sx = (width - total_w) // 2
        sy = int(height * 0.44)
        for idx, s in enumerate(steps):
            active = p >= (idx / n) * 0.75
            bg = pal["accent"] if active and idx == n - 1 else ((30, 56, 92) if active else (20, 30, 48))
            fg = pal["bg1"] if active and idx == n - 1 else pal["text"]
            border = pal["accent"] if active else (58, 76, 104)
            draw.rounded_rectangle([sx, sy, sx + box_w, sy + box_h], radius=22, fill=bg, outline=border, width=4)
            lines = _wrap_text(draw, s, f_step, box_w - 28)
            ty = sy + (box_h - len(lines) * 44) // 2
            for ln in lines:
                ty += _draw_centered_text(draw, ln, sx + box_w // 2, ty, f_step, fg) + 6
            if idx < n - 1:
                ax = sx + box_w + 6
                ay = sy + box_h // 2
                draw.line([(ax, ay), (ax + gap - 18, ay)], fill=pal["accent2"] if active else pal["muted"], width=6)
                draw.polygon([(ax + gap - 20, ay - 12), (ax + gap - 20, ay + 12), (ax + gap - 4, ay)], fill=pal["accent2"] if active else pal["muted"])
            sx += box_w + gap
    return img


def render_motion_clip(
    spec: dict,
    duration: float,
    width: int,
    height: int,
    out_mp4: Path,
    ffmpeg_bin: str,
    category: str = "",
    fps: int = 24,
) -> Path | None:
    """Render an animated 30fps-compatible H.264 MP4 segment from a motion spec."""
    seg_dur = max(1.5, float(duration))
    vtype = (spec.get("type") or "").strip().lower()

    if vtype == "ai_image":
        return render_ai_ken_burns(spec.get("prompt", ""), seg_dur, width, height, out_mp4, ffmpeg_bin)

    pal = _pick_palette(spec.get("palette") or category)
    renderer = {
        "stat": _render_stat_frame,
        "bars": _render_bars_frame,
        "rule": _render_rule_frame,
        "flow": _render_flow_frame,
    }.get(vtype)
    if renderer is None:
        return None

    total_frames = max(12, int(round(seg_dur * fps)))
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
            frame = renderer(width, height, spec, pal, p)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        rc = proc.wait(timeout=120)
        if rc != 0 or not out_mp4.exists():
            return None
        return out_mp4
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
        return None


def _fetch_ai_image(prompt: str, width: int, height: int, out_png: Path) -> bool:
    """Download a custom AI illustration via Pollinations.ai (keyless fallback)."""
    if not prompt.strip():
        return False
    encoded = urllib.parse.quote(f"{prompt}, cinematic documentary lighting, ultra crisp, no text, no watermark")
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&nologo=true&seed={abs(hash(prompt)) % 99999}"
    try:
        resp = requests.get(url, timeout=45)
        if resp.status_code == 200 and len(resp.content) > 15_000:
            out_png.write_bytes(resp.content)
            return True
    except Exception:
        return False
    return False


def render_ai_ken_burns(
    prompt: str,
    duration: float,
    width: int,
    height: int,
    out_mp4: Path,
    ffmpeg_bin: str,
) -> Path | None:
    """Generate an AI illustration and animate it with smooth Ken Burns zoompan."""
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
