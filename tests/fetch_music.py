"""Download the background music tracks.

The player gets a small playlist of royalty-free-ish dark phonk and lo-fi
tracks (sourced from public GitHub collections) and can switch between them
or turn the music off entirely.

Run:  python -m tests.fetch_music
"""
from __future__ import annotations

import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# The Windows console uses cp1251, which cannot print every track title.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

AUDIO = Path(__file__).resolve().parent.parent / "webapp" / "audio"

# The lo-fi collection — this is the style that was asked for ("Atlas" and
# everything in that vein).  The dark phonk set is gone.
LOFI_REPO = ("yuuniji/music", "main", "lofi_beats")

# The tracks to use, in playlist order.  "Atlas" is the reference track.
LOFI_TRACKS = [
    ("25-Atlas_by_Mozzie.mp3", "Atlas — Mozzie"),
    ("48-Amelie_by_Mozzie.mp3", "Amelie — Mozzie"),
    ("42-Summer_Terrace_by_Casiio,_and_Kainbeats.mp3", "Summer Terrace — Casiio"),
    ("31-Pool_Days_by_Smoke_Trees,_and_Lito_Akari.mp3", "Pool Days — Smoke Trees"),
    ("12-Easy_Days_by_Kainbeats,_and_YODAKA.mp3", "Easy Days — Kainbeats"),
    ("40-Social_Skills_by_Phlocalyst.mp3", "Social Skills — Phlocalyst"),
    ("24-maybe_by_Beats_on_21st.mp3", "Maybe — Beats on 21st"),
    ("38-bustin'_out_by_Rustique_Beats.mp3", "Bustin Out — Rustique Beats"),
    ("44-Under_the_Pressure_by_Cotton_Candy_Boulevard.mp3", "Under the Pressure"),
    ("43-Trunk_Bay_by_Mono_Moon.mp3", "Trunk Bay — Mono Moon"),
    ("49-Kristall_by_milligon.mp3", "Kristall — milligon"),
    ("41-Gentle_Giraffe_by_Elffire.mp3", "Gentle Giraffe — Elffire"),
]

UA = {"User-Agent": "dsh-casino/1.0"}


def _get(url: str) -> bytes:
    # GitHub hands out download URLs that are already partly encoded, so
    # re-encoding the whole path would double-encode the escapes.  Only the
    # file name is encoded here, and the rest of the URL is left alone.
    parts = urllib.parse.urlsplit(url)
    path = parts.path
    if "/" in path:
        head, _, name = path.rpartition("/")
        name = urllib.parse.quote(urllib.parse.unquote(name), safe="~()!*-._")
        path = f"{head}/{name}"
    safe_url = urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, parts.query, parts.fragment))
    req = urllib.request.Request(safe_url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def _list_tracks(repo: str, branch: str, folder: str) -> list[tuple[str, str]]:
    """Return (name, download_url) for every audio file in the folder."""
    api = f"https://api.github.com/repos/{repo}/contents/{folder}?ref={branch}"
    req = urllib.request.Request(api, headers={**UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        import json

        items = json.load(resp)

    out: list[tuple[str, str]] = []
    for item in items:
        if item.get("type") != "file":
            continue
        name = item["name"]
        if not name.lower().endswith((".mp3", ".ogg")):
            continue
        out.append((name, item["download_url"]))
    return out


def _clean(name: str) -> str:
    """Turn a file name into a readable track title."""
    stem = re.sub(r"\.(mp3|ogg)$", "", name, flags=re.I)
    stem = re.sub(r"^SpotiDown\.App\s*-\s*", "", stem, flags=re.I)
    stem = re.sub(r"^SpotiDown\.App\s*", "", stem, flags=re.I)
    stem = re.sub(r"\s*_\s*", " ", stem)
    stem = re.sub(r"\s+", " ", stem).strip()
    return stem[:70] or "track"


def main() -> None:
    AUDIO.mkdir(parents=True, exist_ok=True)

    # The phonk files are gone — drop whatever is left from the old set.
    for old in AUDIO.glob("phonk-*.ogg"):
        old.unlink()
        print(f"  removed {old.name}")

    available = {name: url for name, url in _list_tracks(*LOFI_REPO)}

    manifest: list[dict] = []
    for index, (source, title) in enumerate(LOFI_TRACKS, start=1):
        url = available.get(source)
        if not url:
            print(f"  missing on the source: {source}")
            continue
        filename = f"track-{index:02d}.mp3"
        target = AUDIO / filename
        if not target.exists() or target.stat().st_size < 1000:
            print(f"  downloading {filename} <- {title}")
            try:
                data = _get(url)
            except Exception as exc:  # a dead link must not stop the batch
                print(f"    skipped: {exc}")
                if target.exists():
                    target.unlink()
                continue
            target.write_bytes(data)
        else:
            print(f"  have {filename}")
        manifest.append(
            {
                "file": f"/webapp/audio/{filename}",
                "title": title,
                "kb": target.stat().st_size // 1024,
            }
        )

    # Drop the leftovers of the old numbered lo-fi files.
    for old in AUDIO.glob("lofi-*.mp3"):
        old.unlink()
        print(f"  removed {old.name}")

    import json

    (AUDIO / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n{len(manifest)} tracks, total {sum(m['kb'] for m in manifest)} KB")
    for m in manifest:
        print(f"  {m['file']}  {m['kb']}KB  {m['title']}")


def refresh_manifest() -> None:
    """Rewrite the manifest so the sizes match the files on disk.

    The audio is compressed after it is downloaded, so the sizes in the
    manifest have to be read again from the files themselves.
    """
    path = AUDIO / "manifest.json"
    if not path.exists():
        return
    import json

    manifest = json.loads(path.read_text(encoding="utf-8"))
    for item in manifest:
        file_path = AUDIO / Path(item["file"]).name
        if file_path.exists():
            item["kb"] = file_path.stat().st_size // 1024
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("manifest sizes refreshed")


if __name__ == "__main__":
    main()
