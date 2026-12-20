"""Render the in-game artwork.

The games used to be plain emoji, which looked cheap.  Each game now gets
real artwork:

* ``shell-0.png`` .. ``shell-2.png`` — three upturned glasses for the shells
  game, plus the ball that hides under one of them;
* ``plinko-peg.png``, ``plinko-ball.png`` — the plinko board;
* ``dart.png`` — the dart for the darts board;
* ``wheel-hub.png`` — the hub of the fortune wheel.

Run:  python -m tests.build_game_art
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

IMG = Path(__file__).resolve().parent.parent / "webapp" / "img"

TRANSPARENT = (0, 0, 0, 0)


def _glass(index: int) -> Image.Image:
    """An upturned glass — wide at the top, narrow at the bottom.

    The glass is drawn upside down, the way it sits on the table: the wide
    opening is on top and the stem points down.  Each glass gets its own
    tint and a slightly different angle so the three do not look copied.
    """
    w, h = 220, 300
    img = Image.new("RGBA", (w, h), TRANSPARENT)
    d = ImageDraw.Draw(img)

    # a different tint per glass: blue, violet, teal
    tints = [
        ((148, 190, 240), (226, 240, 255)),
        ((178, 168, 240), (238, 232, 255)),
        ((140, 214, 214), (214, 248, 244)),
    ]
    body_col, edge_col = tints[index % len(tints)]

    # the body: a trapezoid, wide at the top
    top_w, bottom_w = 190, 92
    top = 40
    body = [(w / 2 - top_w / 2, top), (w / 2 + top_w / 2, top),
            (w / 2 + bottom_w / 2, h - 70), (w / 2 - bottom_w / 2, h - 70)]

    glass = Image.new("RGBA", (w, h), TRANSPARENT)
    gd = ImageDraw.Draw(glass)
    gd.polygon(body, fill=body_col + (90,))
    gd.polygon(body, outline=edge_col + (210,), width=7)

    # the rim
    gd.ellipse([w / 2 - top_w / 2, top - 22, w / 2 + top_w / 2, top + 22],
               fill=body_col + (70,), outline=edge_col + (220,), width=7)

    # the stem and the foot
    gd.rectangle([w / 2 - 11, h - 70, w / 2 + 11, h - 30], fill=edge_col + (170,))
    gd.ellipse([w / 2 - 58, h - 36, w / 2 + 58, h - 12],
               fill=edge_col + (180,), outline=edge_col + (210,), width=4)

    # the highlight
    gd.polygon([(w / 2 - top_w / 2 + 26, top + 26), (w / 2 - top_w / 2 + 54, top + 26),
                (w / 2 - bottom_w / 2 + 24, h - 84), (w / 2 - bottom_w / 2 + 10, h - 84)],
               fill=(255, 255, 255, 70))

    img.alpha_composite(glass)

    # a soft shadow under the glass
    shadow = Image.new("RGBA", (w, h), TRANSPARENT)
    sd = ImageDraw.Draw(shadow)
    sd.ellipse([w / 2 - 62, h - 34, w / 2 + 62, h - 6], fill=(0, 0, 0, 110))
    shadow = shadow.filter(ImageFilter.GaussianBlur(9))
    out = Image.new("RGBA", (w, h), TRANSPARENT)
    out.alpha_composite(shadow)
    out.alpha_composite(img)

    # A slightly different angle for each glass.
    angle = (-4, 0, 4)[index % 3]
    if angle:
        out = out.rotate(angle, resample=Image.BICUBIC, expand=True)
    return out


def _ball() -> Image.Image:
    """The ball that hides under a glass."""
    size = 120
    img = Image.new("RGBA", (size, size), TRANSPARENT)
    d = ImageDraw.Draw(img)
    d.ellipse([12, 12, size - 12, size - 12], fill=(220, 38, 38, 255))
    d.ellipse([12, 12, size - 12, size - 12], outline=(255, 120, 120, 220), width=4)
    d.ellipse([34, 30, 56, 48], fill=(255, 190, 190, 220))
    return img


def _plinko_peg() -> Image.Image:
    """A nail on the plinko board."""
    size = 44
    img = Image.new("RGBA", (size, size), TRANSPARENT)
    d = ImageDraw.Draw(img)
    d.ellipse([8, 8, size - 8, size - 8], fill=(120, 140, 180, 255))
    d.ellipse([13, 12, size - 13, size - 12], fill=(180, 200, 235, 255))
    d.ellipse([15, 14, 24, 21], fill=(255, 255, 255, 220))
    return img


def _plinko_ball() -> Image.Image:
    """The ball that falls through the plinko board."""
    size = 64
    img = Image.new("RGBA", (size, size), TRANSPARENT)
    d = ImageDraw.Draw(img)
    d.ellipse([6, 6, size - 6, size - 6], fill=(245, 200, 60, 255))
    d.ellipse([6, 6, size - 6, size - 6], outline=(255, 235, 150, 230), width=3)
    d.ellipse([16, 14, 30, 26], fill=(255, 250, 210, 230))
    return img


def _dart() -> Image.Image:
    """A dart, seen from the side."""
    w, h = 220, 120
    img = Image.new("RGBA", (w, h), TRANSPARENT)
    d = ImageDraw.Draw(img)

    # the shaft
    d.line([(20, h - 22), (w - 62, 30)], fill=(226, 232, 240, 255), width=13)
    d.line([(20, h - 22), (w - 62, 30)], fill=(160, 175, 195, 255), width=5)

    # the flight
    d.polygon([(30, h - 40), (78, h - 30), (66, h - 6), (22, h - 14)],
              fill=(239, 68, 68, 255))
    d.polygon([(40, h - 20), (86, h - 30), (78, h - 6), (34, h - 2)],
              fill=(56, 189, 248, 255))

    # the point
    d.polygon([(w - 74, 22), (w - 8, 60), (w - 62, 40)], fill=(226, 232, 240, 255))
    d.polygon([(w - 30, 42), (w - 6, 60), (w - 18, 54)], fill=(203, 213, 225, 255))

    return img


def _wheel_hub() -> Image.Image:
    """The hub in the middle of the fortune wheel."""
    size = 160
    img = Image.new("RGBA", (size, size), TRANSPARENT)
    d = ImageDraw.Draw(img)
    d.ellipse([6, 6, size - 6, size - 6], fill=(30, 41, 59, 255),
              outline=(100, 116, 139, 255), width=6)
    d.ellipse([26, 26, size - 26, size - 26], fill=(14, 165, 233, 255))
    d.ellipse([40, 40, 62, 58], fill=(186, 230, 253, 235))
    return img


ART = {
    "shell-0.png": lambda: _glass(0),
    "shell-1.png": lambda: _glass(1),
    "shell-2.png": lambda: _glass(2),
    "ball.png": _ball,
    "plinko-peg.png": _plinko_peg,
    "plinko-ball.png": _plinko_ball,
    "dart.png": _dart,
    "wheel-hub.png": _wheel_hub,
}


def main() -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    print("Rendering game artwork...")
    for name, fn in ART.items():
        img = fn()
        img.save(IMG / name, "PNG", optimize=True)
        print(f"  saved {name} ({(IMG / name).stat().st_size // 1024} KB, {img.size[0]}x{img.size[1]})")


if __name__ == "__main__":
    main()
