"""Audit every image used by the web app.

Checks that each referenced file exists, is a valid image and is not a
duplicate of another one.  Run after changing the asset set.

Run:  python -m tests.check_images
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

BASE = Path(__file__).resolve().parent.parent
WEBAPP = BASE / "webapp"
IMG_DIR = WEBAPP / "img"

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


def referenced_paths() -> set[str]:
    """Every /webapp/img/... path mentioned in the source."""
    refs: set[str] = set()
    sources = list(WEBAPP.rglob("*.js")) + list(WEBAPP.rglob("*.html"))
    sources += list((BASE / "bot").rglob("*.py"))
    for src in sources:
        try:
            text = src.read_text(encoding="utf-8")
        except OSError:
            continue
        for token in text.replace("'", '"').split('"'):
            token = token.strip()
            if token.startswith("/webapp/img/") and len(token) > len("/webapp/img/"):
                refs.add(token.rsplit(".", 1)[0] + "." + token.rsplit(".", 1)[1])
    return refs


def main() -> None:
    print("=== Referenced images exist ===")
    refs = sorted(referenced_paths())
    for ref in refs:
        path = WEBAPP / ref.replace("/webapp/", "", 1)
        exists = path.exists()
        check(f"{ref:<34}", exists, "" if exists else "MISSING")
        if exists:
            try:
                with Image.open(path) as im:
                    im.verify()
                size = path.stat().st_size
                check(f"  valid image ({size // 1024} KB)", size > 0)
            except Exception as exc:
                check("  valid image", False, str(exc)[:60])

    print("\n=== No duplicate images ===")
    digests: dict[str, list[str]] = {}
    for img in sorted(IMG_DIR.glob("*.png")):
        digest = hashlib.sha256(img.read_bytes()).hexdigest()
        digests.setdefault(digest, []).append(img.name)
    for digest, names in digests.items():
        if len(names) > 1:
            check(f"unique: {', '.join(names)}", False, "identical files")
    if not any(len(n) > 1 for n in digests.values()):
        check("all images are distinct", True, f"{len(digests)} files")

    print("\n=== Every file in img/ is referenced ===")
    used = {p.rsplit("/", 1)[-1] for p in refs}
    # These are uploaded to BotFather, not used by the page itself.
    external = {
        "webapp-icon.png",
        "webapp-icon-512.png",
        "webapp-photo-640x360.png",
    }
    for img in sorted(IMG_DIR.glob("*.png")):
        if img.name in external:
            print(f"  PASS  {img.name:<24} external (BotFather)")
            continue
        check(f"{img.name:<24} used", img.name in used, "unused")

    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
