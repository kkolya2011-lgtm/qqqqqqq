"""Render the six game cover images.

The original covers were downloaded from various hosts and several of them
turned out to be the same artwork, so the covers are generated here instead:
each game gets its own recognisable symbol on the casino's dark palette.

Run:  python -m tests.build_covers
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

IMG = Path(__file__).resolve().parent.parent / "webapp" / "img"

W, H = 480, 270
BG_TOP = (8, 12, 24)
BG_BOT = (20, 32, 72)
GLOW = (59, 130, 246)
GOLD = (250, 204, 21)
GREEN = (16, 185, 129)


def _base() -> Image.Image:
    img = Image.new("RGB", (W, H), BG_TOP)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line(
            [(0, y), (W, y)],
            fill=(
                int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t),
                int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t),
                int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t),
            ),
        )
    # soft blue glow
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W * 0.18, -H * 0.35, W * 0.82, H * 1.05], fill=(30, 62, 150))
    glow = glow.filter(ImageFilter.GaussianBlur(70))
    return Image.blend(img, glow, 0.42)


def _finish(img: Image.Image, name: str) -> None:
    """Add a vignette and a bottom scrim so the title stays readable."""
    vig = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-W * 0.25, -H * 0.35, W * 1.25, H * 1.35], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(90))
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    img = Image.composite(img, dark, vig)

    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(int(H * 0.62), H):
        a = int(210 * (y - H * 0.62) / (H * 0.38))
        sd.line([(0, y), (W, y)], fill=(0, 0, 0, a))
    img = Image.alpha_composite(img.convert("RGBA"), scrim).convert("RGB")

    img.save(IMG / name, "PNG", optimize=True)
    print(f"  saved {name} ({(IMG / name).stat().st_size // 1024} KB)")


def cover_shells() -> Image.Image:
    img = _base()
    d = ImageDraw.Draw(img)
    cx, cy = W / 2, H / 2 - 8
    # three shells
    for i, dx in enumerate((-62, 0, 62)):
        x = cx + dx
        d.ellipse([x - 40, cy - 30, x + 40, cy + 34], fill=(226, 208, 180))
        d.ellipse([x - 40, cy - 30, x + 40, cy + 6], fill=(246, 233, 209))
        for k in range(6):
            a = math.pi * k / 6
            d.arc(
                [x - 34 + 8 * math.cos(a), cy - 26 + 10 * math.sin(a),
                 x + 34 + 8 * math.cos(a), cy + 30 + 10 * math.sin(a)],
                200, 340, fill=(196, 168, 132), width=2,
            )
        d.ellipse([x - 9, cy - 22, x + 9, cy - 4], fill=(250, 205, 90))
    # ball under the middle shell
    d.ellipse([cx - 12, cy + 6, cx + 12, cy + 30], fill=(235, 235, 240))
    return img


def cover_crane() -> Image.Image:
    img = _base()
    d = ImageDraw.Draw(img)
    # claw arm
    d.line([(70, 60), (W - 90, 58)], fill=(90, 110, 150), width=12)
    d.line([(W - 90, 58), (W - 90, 150)], fill=(90, 110, 150), width=8)
    # claw
    d.arc([W - 116, 150, W - 64, 215], 0, 180, fill=GOLD, width=10)
    d.arc([W - 116, 150, W - 64, 215], 180, 360, fill=GOLD, width=10)
    # prize box
    d.rounded_rectangle([70, 150, 175, 235], radius=8, fill=(150, 60, 220))
    d.rectangle([70, 178, 175, 196], fill=(196, 96, 255))
    d.rectangle([112, 150, 133, 235], fill=(210, 130, 255))
    return img


def cover_roulette() -> Image.Image:
    img = _base()
    d = ImageDraw.Draw(img)
    cx, cy, r = W / 2, H / 2 + 6, 96
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(120, 26, 30))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=GOLD, width=7)
    d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=GOLD)
    cols = [GREEN, (220, 30, 40), (0, 0, 0)]
    seg = 18
    for i in range(seg):
        a0 = math.radians(i * 360 / seg - 90)
        a1 = math.radians((i + 1) * 360 / seg - 90)
        d.pieslice(
            [cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8],
            i * 360 / seg, (i + 1) * 360 / seg,
            fill=cols[i % 3], outline=(245, 245, 245), width=2,
        )
        _ = (a0, a1)
    # pointer
    d.polygon([(cx, cy - r - 26), (cx - 13, cy - r - 4), (cx + 13, cy - r - 4)], fill=(255, 255, 255))
    return img


def cover_rocket() -> Image.Image:
    img = _base()
    d = ImageDraw.Draw(img)
    cx = W / 2
    # body
    d.rounded_rectangle([cx - 42, 70, cx + 42, 200], radius=40, fill=(226, 232, 240))
    d.polygon([(cx - 42, 150), (cx - 82, 205), (cx - 42, 195)], fill=(220, 40, 40))
    d.polygon([(cx + 42, 150), (cx + 82, 205), (cx + 42, 195)], fill=(220, 40, 40))
    d.ellipse([cx - 26, 96, cx + 26, 148], fill=(59, 130, 246))
    # flame
    for i, (w, col) in enumerate([(46, (255, 170, 40)), (30, (255, 90, 20)), (16, (255, 235, 150))]):
        d.polygon(
            [(cx - w, 198), (cx + w, 198), (cx, 198 + 46 + i * 14)],
            fill=col,
        )
    # stars
    for sx, sy in ((58, 52), (W - 74, 44), (W - 52, 96)):
        d.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], fill=(255, 255, 255))
    return img


def cover_mines() -> Image.Image:
    img = _base()
    d = ImageDraw.Draw(img)
    # grid of squares
    cols, rows = 5, 4
    gw, gh = 62, 52
    ox = (W - cols * gw) / 2
    oy = 58
    for r in range(rows):
        for c in range(cols):
            x0, y0 = ox + c * gw, oy + r * gh
            d.rounded_rectangle([x0 + 4, y0 + 4, x0 + gw - 6, y0 + gh - 6], radius=6,
                                fill=(28, 38, 62), outline=(60, 80, 130), width=2)
    # one mine
    mx, my = ox + 2 * gw + gw / 2, oy + 1 * gh + gh / 2
    d.ellipse([mx - 18, my - 18, mx + 18, my + 18], fill=(30, 30, 36))
    d.ellipse([mx - 18, my - 18, mx + 18, my + 18], outline=(90, 90, 100), width=2)
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        d.line(
            [(mx - 24 * math.cos(a), my - 24 * math.sin(a)),
             (mx + 24 * math.cos(a), my + 24 * math.sin(a))],
            fill=(70, 70, 80), width=4,
        )
    d.ellipse([mx - 7, my - 8, mx + 3, my + 2], fill=(150, 150, 160))
    return img


def cover_upgrader() -> Image.Image:
    img = _base()
    d = ImageDraw.Draw(img)
    cx = W / 2
    # bars
    bar_w, bar_h = 46, 130
    heights = [70, 130, 96]
    for i, h in enumerate(heights):
        x0 = cx - 110 + i * 74
        d.rounded_rectangle([x0, 200 - h, x0 + bar_w, 200], radius=6, fill=(30, 40, 66))
        fill = GLOW if i != 1 else GREEN
        d.rounded_rectangle([x0 + 5, 200 - h + 5, x0 + bar_w - 5, 196], radius=5, fill=fill)
    # up arrow
    d.polygon([(cx - 120, 70), (cx - 92, 34), (cx - 64, 70)], fill=GREEN)
    d.rectangle([cx - 92, 66, cx - 64, 96], fill=GREEN)
    # coin
    d.ellipse([cx + 40, 40, cx + 108, 108], fill=GOLD)
    d.ellipse([cx + 52, 52, cx + 96, 96], outline=(190, 150, 20), width=3)
    d.text((cx + 60, 56), "T", fill=(120, 90, 10))
    return img


def cover_plinko() -> Image.Image:
    img = _base()
    d = ImageDraw.Draw(img)
    cx = W / 2
    # a triangle of pegs
    for r in range(6):
        count = r + 2
        for c in range(count):
            px = cx - 120 + c * (240 / (count + 1))
            py = 40 + r * 26
            d.ellipse([px - 4, py - 4, px + 4, py + 4], fill=(90, 110, 160))
    # the ball
    d.ellipse([cx - 12, 34, cx + 12, 58], fill=GOLD)
    # the slots
    for i in range(7):
        x0 = cx - 150 + i * 43
        col = GOLD if i in (0, 6) else (GREEN if i in (2, 4) else (40, 55, 92))
        d.rounded_rectangle([x0 + 3, 200, x0 + 38, 236], radius=5, fill=col)
    return img


def cover_darts() -> Image.Image:
    img = _base()
    d = ImageDraw.Draw(img)
    cx, cy = W / 2, 118
    for r, col in ((104, (26, 34, 56)), (62, (40, 20, 26)), (30, (150, 30, 40)), (10, GOLD)):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline=(70, 90, 140), width=2)
    # the dart
    d.line([(cx + 90, cy - 80), (cx + 6, cy - 4)], fill=(226, 232, 240), width=4)
    d.polygon([(cx + 8, cy - 6), (cx - 12, cy - 2), (cx + 2, cy - 18)], fill=(239, 68, 68))
    return img


def cover_wheel() -> Image.Image:
    img = _base()
    d = ImageDraw.Draw(img)
    cx, cy = W / 2, 128
    r = 92
    colors = [
        (31, 41, 55), (6, 95, 70), (30, 64, 175), (161, 98, 7),
        (194, 65, 12), (185, 28, 28), (107, 33, 168), (14, 116, 144),
    ]
    for i, col in enumerate(colors):
        a0 = math.radians(i * 45 - 90)
        a1 = math.radians((i + 1) * 45 - 90)
        d.pieslice([cx - r, cy - r, cx + r, cy + r], i * 45, (i + 1) * 45, fill=col,
                   outline=(12, 18, 32), width=2)
    d.ellipse([cx - 20, cy - 20, cx + 20, cy + 20], fill=(30, 41, 59), outline=(100, 116, 139), width=2)
    d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(34, 211, 238))
    # the pointer
    d.polygon([(cx, cy - r - 16), (cx - 11, cy - r - 34), (cx + 11, cy - r - 34)], fill=(248, 250, 252))
    return img


def cover_rps() -> Image.Image:
    img = _base()
    d = ImageDraw.Draw(img)
    cy = 126
    # rock
    d.ellipse([70, cy - 46, 160, cy + 44], fill=(100, 116, 139))
    d.ellipse([92, cy - 60, 140, cy - 16], fill=(130, 148, 170))
    # scissors
    d.line([(250, cy - 50), (300, cy + 40)], fill=(203, 213, 225), width=11)
    d.line([(320, cy - 50), (270, cy + 40)], fill=(203, 213, 225), width=11)
    d.ellipse([238, cy + 26, 268, cy + 56], fill=(226, 232, 240))
    d.ellipse([300, cy + 26, 330, cy + 56], fill=(226, 232, 240))
    # paper
    d.rounded_rectangle([358, cy - 52, 452, cy + 44], radius=8, fill=(240, 240, 245))
    for i in range(3):
        d.line([(374, cy - 26 + i * 22), (436, cy - 26 + i * 22)], fill=(160, 170, 185), width=4)
    return img


COVERS = {
    "game-shells.png": cover_shells,
    "game-crane.png": cover_crane,
    "game-roulette.png": cover_roulette,
    "game-rocket.png": cover_rocket,
    "game-mines.png": cover_mines,
    "game-upgrader.png": cover_upgrader,
    "game-plinko.png": cover_plinko,
    "game-darts.png": cover_darts,
    "game-wheel.png": cover_wheel,
    "game-rps.png": cover_rps,
}


def main() -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    print("Rendering game covers...")
    for name, fn in COVERS.items():
        _finish(fn(), name)


if __name__ == "__main__":
    main()
