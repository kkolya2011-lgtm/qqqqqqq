"""Report which NFT image each game cover actually is.

The game covers were downloaded from various hosts; this makes sure none of
them silently duplicates a case item (or points at the wrong game).

Run:  python -m tests.check_covers
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

IMG = Path(__file__).resolve().parent.parent / "webapp" / "img"

NFT_NAMES = [
    "gram.png", "bear.png", "heart.png", "ton.png", "ring.png", "pop.png",
    "egg.png", "snake.png", "hat.png", "cat.png", "lamp.png", "shard.png",
    "icecream.png",
]
GAME_NAMES = [
    "game-shells.png", "game-crane.png", "game-roulette.png",
    "game-rocket.png", "game-mines.png", "game-upgrader.png",
]


def signature(path: Path) -> bytes:
    img = Image.open(path).convert("RGB").resize((16, 16))
    return bytes(bytearray(v for px in img.getdata() for v in px))


def distance(a: bytes, b: bytes) -> int:
    return sum(abs(x - y) for x, y in zip(a, b))


def main() -> None:
    nfts = {n: signature(IMG / n) for n in NFT_NAMES if (IMG / n).exists()}
    for g in GAME_NAMES:
        path = IMG / g
        if not path.exists():
            print(f"{g:22} MISSING")
            continue
        s = signature(path)
        best = min(nfts.items(), key=lambda kv: distance(kv[1], s))
        kb = path.stat().st_size // 1024
        print(f"{g:22} {kb:>4} KB   closest NFT: {best[0]}")


if __name__ == "__main__":
    main()
