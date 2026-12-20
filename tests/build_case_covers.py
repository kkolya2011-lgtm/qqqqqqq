"""Render the case cover images.

The original covers were downloaded from a photo host and several turned out
to be the same artwork, so each case gets its own generated cover here: the
casino palette plus a distinct colour and the case's own symbol.

Run:  python -m tests.build_case_covers
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

IMG = Path(__file__).resolve().parent.parent / "webapp" / "img"

W, H = 480, 270

# slug -> (accent, symbol)
CASES: dict[str, tuple[tuple[int, int, int], str]] = {
    "case-free": ((16, 185, 129), "gift"),
    "case-1": ((59, 130, 246), "crate"),
    "case-2": ((99, 102, 241), "crate"),
    "case-3": ((139, 92, 246), "crate"),
    "case-5": ((236, 72, 153), "crate"),
    "case-10": ((245, 158, 11), "crate"),
    "case-15": ((250, 204, 21), "crown"),
}


def _base(accent: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGB", (W, H), (8, 12, 24))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line(
            [(0, y), (W, y)],
            fill=(
                int(8 + accent[0] * 0.22 * t),
                int(12 + accent[1] * 0.22 * t),
                int(24 + accent[2] * 0.22 * t),
            ),
        )
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W * 0.22, -H * 0.45, W * 0.78, H * 0.95], fill=accent)
    glow = glow.filter(ImageFilter.GaussianBlur(80))
    return Image.blend(img, glow, 0.40)


def _crate(d: ImageDraw.ImageDraw, cx: int, cy: int, accent) -> None:
    """A closed case with a lid and a lock."""
    w, h = 120, 86
    d.rounded_rectangle([cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2],
                        radius=10, fill=(38, 48, 74), outline=accent, width=4)
    d.rounded_rectangle([cx - w // 2 - 6, cy - h // 2 - 16, cx + w // 2 + 6, cy - h // 2 + 4],
                        radius=8, fill=(52, 64, 96), outline=accent, width=4)
    d.rectangle([cx - 12, cy - h // 2 - 14, cx + 12, cy - h // 2 + 8], fill=accent)


def _gift(d: ImageDraw.ImageDraw, cx: int, cy: int, accent) -> None:
    d.rounded_rectangle([cx - 62, cy - 44, cx + 62, cy + 48], radius=8,
                        fill=(38, 48, 74), outline=accent, width=4)
    d.rectangle([cx - 70, cy - 58, cx + 70, cy - 26], fill=accent)
    d.rectangle([cx - 14, cy - 58, cx + 14, cy + 48], fill=accent)
    # bow
    d.ellipse([cx - 46, cy - 92, cx - 4, cy - 52], outline=accent, width=5)
    d.ellipse([cx + 4, cy - 92, cx + 46, cy - 52], outline=accent, width=5)


def _crown(d: ImageDraw.ImageDraw, cx: int, cy: int, accent) -> None:
    pts = [
        (cx - 78, cy + 40), (cx - 78, cy - 30), (cx - 40, cy + 6),
        (cx, cy - 52), (cx + 40, cy + 6), (cx + 78, cy - 30), (cx + 78, cy + 40),
    ]
    d.polygon(pts, fill=accent, outline=(255, 255, 255))
    for px, py, r in [(cx - 78, cy - 34, 8), (cx, cy - 56, 10), (cx + 78, cy - 34, 8)]:
        d.ellipse([px - r, py - r, px + r, py + r], fill=(255, 240, 160))
    d.rounded_rectangle([cx - 80, cy + 38, cx + 80, cy + 56], radius=6, fill=accent)


def _finish(img: Image.Image, name: str) -> None:
    vig = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-W * 0.25, -H * 0.35, W * 1.25, H * 1.35], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(90))
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    img = Image.composite(img, dark, vig)

    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(int(H * 0.68), H):
        a = int(190 * (y - H * 0.68) / (H * 0.32))
        sd.line([(0, y), (W, y)], fill=(0, 0, 0, a))
    img = Image.alpha_composite(img.convert("RGBA"), scrim).convert("RGB")

    img.save(IMG / name, "PNG", optimize=True)
    print(f"  saved {name} ({(IMG / name).stat().st_size // 1024} KB)")


def main() -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    print("Rendering case covers...")
    for slug, (accent, symbol) in CASES.items():
        img = _base(accent)
        d = ImageDraw.Draw(img)
        cx, cy = W // 2, H // 2 - 14
        if symbol == "gift":
            _gift(d, cx, cy, accent)
        elif symbol == "crown":
            _crown(d, cx, cy, accent)
        else:
            _crate(d, cx, cy, accent)
        # a few sparkles so the covers are not identical in shape either
        for i, (sx, sy, r) in enumerate([(60, 46, 4), (W - 76, 58, 3), (W - 54, 108, 5), (78, 96, 3)]):
            tw = 0.6 + 0.4 * math.sin(i * 1.7 + len(slug))
            rr = r * tw
            d.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], fill=(255, 255, 255))
        _finish(img, f"{slug}.png")


if __name__ == "__main__":
    main()
