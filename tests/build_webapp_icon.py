"""Render the WebApp icons for BotFather.

BotFather wants a 640x640 PNG for the WebApp icon.  Two versions are made:
a colourful one for the icon itself and a simpler one for the splash.

Run:  python -m tests.build_webapp_icon
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

OUT = Path(__file__).resolve().parent.parent / "webapp" / "img"
SIZE = 640

BG_TOP = (10, 14, 30)
BG_BOT = (26, 40, 92)
GOLD = (250, 204, 21)
BLUE = (59, 130, 246)
GREEN = (16, 185, 129)


def _background() -> Image.Image:
    img = Image.new("RGB", (SIZE, SIZE), BG_TOP)
    d = ImageDraw.Draw(img)
    for y in range(SIZE):
        t = y / SIZE
        d.line(
            [(0, y), (SIZE, y)],
            fill=(
                int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t),
                int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t),
                int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t),
            ),
        )
    glow = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([SIZE * 0.10, -SIZE * 0.10, SIZE * 0.90, SIZE * 0.72], fill=(40, 80, 190))
    glow = glow.filter(ImageFilter.GaussianBlur(110))
    return Image.blend(img, glow, 0.45)


def _card(d: ImageDraw.ImageDraw) -> None:
    """The casino case in the middle."""
    cx, cy = SIZE / 2, SIZE / 2
    w, h = 300, 250

    # glow behind the case
    glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle(
        [cx - w / 2 - 20, cy - h / 2 - 30, cx + w / 2 + 20, cy + h / 2 + 30],
        radius=60, fill=(59, 130, 246, 90),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(40))
    d._image.alpha_composite(glow) if hasattr(d, "_image") and d._image.mode == "RGBA" else None

    # body
    d.rounded_rectangle(
        [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
        radius=26, fill=(28, 38, 68), outline=GOLD, width=10,
    )
    # lid
    d.rounded_rectangle(
        [cx - w / 2 - 22, cy - h / 2 - 54, cx + w / 2 + 22, cy - h / 2 + 14],
        radius=22, fill=(40, 54, 96), outline=GOLD, width=10,
    )
    # the lock
    d.rounded_rectangle(
        [cx - 34, cy - h / 2 - 46, cx + 34, cy - h / 2 + 24],
        radius=12, fill=GOLD,
    )
    # a spark on the lock
    d.ellipse([cx - 12, cy - h / 2 - 30, cx + 12, cy - h / 2 - 6], fill=(60, 40, 6))


def _stars(d: ImageDraw.ImageDraw) -> None:
    for i in range(40):
        a = i * 2.399963  # golden angle
        r = 30 + (i % 9) * 33
        x = SIZE / 2 + math.cos(a) * r * 1.25
        y = SIZE / 2 + math.sin(a) * r
        if not (40 < x < SIZE - 40 and 40 < y < SIZE - 40):
            continue
        s = 2 + (i % 3)
        d.ellipse([x - s, y - s, x + s, y + s], fill=(255, 255, 255))


def _coin(d: ImageDraw.ImageDraw) -> None:
    """A TON coin in the corner."""
    cx, cy = SIZE * 0.80, SIZE * 0.80
    r = 74
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(180, 140, 20), outline=GOLD, width=8)
    d.ellipse([cx - r + 16, cy - r + 16, cx + r - 16, cy + r - 16], outline=(220, 180, 40), width=5)
    d.ellipse([cx - 30, cy - 30, cx + 30, cy + 30], fill=(240, 200, 60))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    img = _background().convert("RGBA")
    d = ImageDraw.Draw(img)
    _stars(d)
    _card(d)
    _coin(d)

    out = img.convert("RGB")
    icon = OUT / "webapp-icon.png"
    out.save(icon, "PNG", optimize=True)
    print(f"  saved {icon.name} ({icon.stat().st_size // 1024} KB, {out.size[0]}x{out.size[1]})")

    # A square version of the same art, handy for other places.
    square = OUT / "webapp-icon-512.png"
    out.resize((512, 512), Image.LANCZOS).save(square, "PNG", optimize=True)
    print(f"  saved {square.name} ({square.stat().st_size // 1024} KB)")

    # BotFather asks for a 640x360 photo for the web app — the same art,
    # cropped to a wide banner.
    banner = out.crop((0, 90, 640, 450)).resize((640, 360), Image.LANCZOS)
    banner_path = OUT / "webapp-photo-640x360.png"
    banner.save(banner_path, "PNG", optimize=True)
    print(f"  saved {banner_path.name} ({banner_path.stat().st_size // 1024} KB, 640x360)")


if __name__ == "__main__":
    main()
