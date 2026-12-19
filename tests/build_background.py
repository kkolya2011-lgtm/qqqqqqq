"""Render the animated backdrop as an optimized animated PNG (APNG).

Railway's build context skips some binary formats, so the background is
shipped as APNG - universally supported by browsers and picked up by the
static file server.

Run:  python -m tests.build_assets
"""
from __future__ import annotations

import io
import math
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

BASE = Path(__file__).resolve().parent.parent
IMG_DIR = BASE / "webapp" / "img"

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}


def make_background(width: int = 360, height: int = 640, frames: int = 36) -> None:
    """Render a looping animated background (APNG)."""
    out = IMG_DIR / "bg.png"

    base = Image.new("RGB", (width, height), (5, 8, 16))
    draw = ImageDraw.Draw(base)
    for y in range(height):
        t = y / height
        draw.line(
            [(0, y), (width, y)],
            fill=(int(5 + 16 * t), int(8 + 20 * t), int(16 + 44 * t)),
        )

    for cx, cy, rad, col in [
        (int(width * 0.22), int(height * 0.18), 180, (30, 58, 138)),
        (int(width * 0.80), int(height * 0.42), 210, (23, 44, 110)),
        (int(width * 0.45), int(height * 0.78), 240, (16, 40, 90)),
    ]:
        glow = Image.new("RGB", (width, height), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=col)
        glow = glow.filter(ImageFilter.GaussianBlur(radius=70))
        base = Image.blend(base, glow, 0.55)

    base = base.filter(ImageFilter.GaussianBlur(radius=1.0)).convert("RGBA")

    particles = [
        {
            "x": (i * 61) % width,
            "y": (i * 37) % height,
            "r": 1 + (i % 3),
            "speed": 0.25 + (i % 4) * 0.15,
            "alpha": 70 + (i % 4) * 30,
        }
        for i in range(34)
    ]

    pil_frames = []
    for f in range(frames):
        phase = f / frames * 2 * math.pi
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        for p in particles:
            y = (p["y"] - phase * p["speed"] * 10) % (height + 20) - 10
            x = p["x"] + math.sin(phase + p["y"] * 0.02) * 5
            a = int(p["alpha"] * (0.55 + 0.45 * math.sin(phase + p["x"] * 0.05)))
            ld.ellipse(
                [x - p["r"], y - p["r"], x + p["r"], y + p["r"]],
                fill=(130, 175, 255, max(0, a)),
            )
        pil_frames.append(Image.alpha_composite(base.copy(), layer))

    pil_frames[0].save(
        out,
        "PNG",
        save_all=True,
        append_images=pil_frames[1:],
        duration=90,
        loop=0,
        optimize=True,
    )
    print(f"  saved bg.png ({out.stat().st_size // 1024} KB, {frames} frames, {width}x{height})")


def make_poster() -> None:
    """Single-frame poster for browsers that skip APNG."""
    out = IMG_DIR / "bg-poster.jpg"
    src = Image.open(IMG_DIR / "bg.png")
    src.seek(0)
    src.convert("RGB").save(out, "JPEG", quality=72, optimize=True)
    print(f"  saved bg-poster.jpg ({out.stat().st_size // 1024} KB)")


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    print("Rendering background...")
    make_background()
    make_poster()


if __name__ == "__main__":
    main()
