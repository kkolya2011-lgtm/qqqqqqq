"""Generate the animated backdrop and cache the remote NFT images locally.

The original project used a hosted mp4 that is no longer reachable, so we
render our own looping background locally with Pillow and store every remote
image in ``webapp/img`` so the app does not depend on third-party hosts.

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

from bot.core.services.seed_data import (  # noqa: E402
    IMG_BEAR,
    IMG_CASE_1,
    IMG_CASE_10,
    IMG_CASE_FREE,
    IMG_CAT,
    IMG_EGG,
    IMG_GAME_CRANE,
    IMG_GAME_MINES,
    IMG_GAME_ROCKET,
    IMG_GAME_ROULETTE,
    IMG_GAME_SHELLS,
    IMG_GAME_UPGRADER,
    IMG_HAT,
    IMG_HEART,
    IMG_LAMP,
    IMG_POP,
    IMG_RING,
    IMG_SHARD,
    IMG_SNAKE,
    IMG_TON,
)

BASE = Path(__file__).resolve().parent.parent
IMG_DIR = BASE / "webapp" / "img"

# friendly file name -> remote url
IMAGES = {
    "ton.png": IMG_TON,
    "heart.webp": IMG_HEART,
    "bear.png": IMG_BEAR,
    "ring.webp": IMG_RING,
    "lamp.webp": IMG_LAMP,
    "pop.webp": IMG_POP,
    "egg.webp": IMG_EGG,
    "snake.webp": IMG_SNAKE,
    "hat.webp": IMG_HAT,
    "cat.webp": IMG_CAT,
    "shard.webp": IMG_SHARD,
    "case-free.png": IMG_CASE_FREE,
    "case-1.png": IMG_CASE_1,
    "case-10.png": IMG_CASE_10,
    "game-mines.png": IMG_GAME_MINES,
    "game-rocket.png": IMG_GAME_ROCKET,
    "game-upgrader.png": IMG_GAME_UPGRADER,
    "game-crane.png": IMG_GAME_CRANE,
    "game-shells.png": IMG_GAME_SHELLS,
    "game-roulette.png": IMG_GAME_ROULETTE,
    "icon.png": "https://i.ibb.co/ymgpGtpy/images.png",
}

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}


def download_all() -> dict[str, str]:
    """Download every image into webapp/img and return {filename: local_url}."""
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    for name, url in IMAGES.items():
        target = IMG_DIR / name
        if target.exists() and target.stat().st_size > 0:
            mapping[name] = f"/webapp/img/{name}"
            continue
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
            # normalise everything to png so the browser handles it uniformly
            if name.lower().endswith(".webp"):
                out_name = name[: -len(".webp")] + ".png"
            else:
                out_name = name
            img = Image.open(io.BytesIO(data)).convert("RGBA")
            img.thumbnail((512, 512), Image.LANCZOS)
            img.save(IMG_DIR / out_name, "PNG", optimize=True)
            mapping[name] = f"/webapp/img/{out_name}"
            print(f"  saved {out_name} ({img.size[0]}x{img.size[1]})")
        except Exception as exc:
            print(f"  FAILED {name}: {exc}")
            mapping[name] = url  # fall back to the remote url
    return mapping


def make_background(width: int = 480, height: int = 854, frames: int = 48) -> None:
    """Render a looping animated background as an animated WebP.

    Deep blue nebula with slow drifting particles — matches the dark-blue
    palette of the original design.
    """
    out = BASE / "webapp" / "img" / "bg.webp"
    out.parent.mkdir(parents=True, exist_ok=True)

    # Pre-render the static gradient base once.
    base = Image.new("RGB", (width, height), (5, 8, 16))
    draw = ImageDraw.Draw(base)
    for y in range(height):
        t = y / height
        r = int(5 + 18 * t)
        g = int(8 + 22 * t)
        b = int(16 + 48 * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # A few soft blue glows.
    for cx, cy, rad, col in [
        (int(width * 0.22), int(height * 0.18), 220, (30, 58, 138)),
        (int(width * 0.80), int(height * 0.42), 260, (23, 44, 110)),
        (int(width * 0.45), int(height * 0.78), 300, (16, 40, 90)),
    ]:
        glow = Image.new("RGB", (width, height), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=col)
        glow = glow.filter(ImageFilter.GaussianBlur(radius=90))
        base = Image.blend(base, glow, 0.55)

    base = base.filter(ImageFilter.GaussianBlur(radius=1.2))

    # Particles that drift upwards and wrap around.
    particles = []
    for i in range(46):
        particles.append(
            {
                "x": (i * 97) % width,
                "y": (i * 53) % height,
                "r": 1 + (i % 4),
                "speed": 0.25 + (i % 5) * 0.16,
                "alpha": 60 + (i % 5) * 26,
            }
        )

    pil_frames = []
    for f in range(frames):
        phase = f / frames * 2 * math.pi
        frame = base.copy()
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        for p in particles:
            y = (p["y"] - phase * p["speed"] * 12) % (height + 20) - 10
            x = p["x"] + math.sin(phase + p["y"] * 0.02) * 6
            a = int(p["alpha"] * (0.55 + 0.45 * math.sin(phase + p["x"] * 0.05)))
            ld.ellipse(
                [x - p["r"], y - p["r"], x + p["r"], y + p["r"]],
                fill=(120, 170, 255, max(0, a)),
            )
        frame = Image.alpha_composite(frame.convert("RGBA"), layer).convert("RGB")
        pil_frames.append(frame)

    pil_frames[0].save(
        out,
        "WEBP",
        save_all=True,
        append_images=pil_frames[1:],
        duration=80,
        loop=0,
        quality=72,
        method=4,
    )
    print(f"  saved bg.webp ({out.stat().st_size // 1024} KB, {frames} frames)")


def make_static_poster() -> None:
    """A single-frame poster used as the poster attribute of the video tag."""
    out = BASE / "webapp" / "img" / "bg-poster.jpg"
    width, height = 480, 854
    base = Image.new("RGB", (width, height), (5, 8, 16))
    draw = ImageDraw.Draw(base)
    for y in range(height):
        t = y / height
        draw.line(
            [(0, y), (width, y)],
            fill=(int(5 + 20 * t), int(8 + 24 * t), int(16 + 52 * t)),
        )
    for cx, cy, rad, col in [
        (int(width * 0.22), int(height * 0.18), 220, (30, 58, 138)),
        (int(width * 0.80), int(height * 0.42), 260, (23, 44, 110)),
        (int(width * 0.45), int(height * 0.78), 300, (16, 40, 90)),
    ]:
        glow = Image.new("RGB", (width, height), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=col)
        glow = glow.filter(ImageFilter.GaussianBlur(radius=90))
        base = Image.blend(base, glow, 0.55)
    base.save(out, "JPEG", quality=80)
    print(f"  saved bg-poster.jpg ({out.stat().st_size // 1024} KB)")


def main() -> None:
    print("Downloading images...")
    mapping = download_all()
    print("Rendering background...")
    make_background()
    make_static_poster()

    # Write the mapping so the app can use local paths.
    import json

    out = BASE / "bot" / "core" / "assets.py"
    lines = [
        '"""Locally cached image paths (generated by tests/build_assets.py)."""',
        "from __future__ import annotations",
        "",
        "IMAGES: dict[str, str] = {",
    ]
    for key, value in sorted(mapping.items()):
        lines.append(f'    {key!r}: {value!r},')
    lines.append("}")
    lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"  wrote {out}")


if __name__ == "__main__":
    main()
