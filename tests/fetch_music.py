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

# (repo, branch, folder) — the folders are the playlists we mirror.
PHONK_REPO = ("chupep2502/phonk-tracks", "main", "tracks")
LOFI_REPO = ("yuuniji/music", "main", "lofi_beats")

# How many tracks of each kind to take.
PHONK_COUNT = 6
LOFI_COUNT = 4

UA = {"User-Agent": "dsh-casino/1.0"}


def _get(url: str) -> bytes:
    # The file names contain spaces and non-ASCII characters, so the path
    # has to be percent-encoded before it goes into the request.
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(parts.path, safe="/~")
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

    picks: list[tuple[str, str, str]] = []  # (filename, url, title)

    phonk = _list_tracks(*PHONK_REPO)
    # The phonk collection is sorted by file name; take a spread of it.
    step = max(1, len(phonk) // PHONK_COUNT)
    for name, url in phonk[::step][:PHONK_COUNT]:
        picks.append((f"phonk-{len(picks) + 1}.ogg", url, _clean(name)))

    lofi = _list_tracks(*LOFI_REPO)
    step = max(1, len(lofi) // LOFI_COUNT)
    for name, url in lofi[::step][:LOFI_COUNT]:
        picks.append((f"lofi-{len(picks) + 1}.mp3", url, _clean(name)))

    manifest: list[dict] = []
    for filename, url, title in picks:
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

    # Top the playlist up to ten tracks with the known-good lo-fi files.
    if len(manifest) < 10:
        extra = [
            ("lofi-9.mp3",
             "https://raw.githubusercontent.com/yuuniji/music/main/lofi_beats/11-Looking_Up_by_Mr._Kafeer,_and_Leavv.mp3",
             "Looking Up"),
            ("lofi-10.mp3",
             "https://raw.githubusercontent.com/yuuniji/music/main/lofi_beats/21-No_Tomorrow_by_Zmeyev.mp3",
             "No Tomorrow"),
            ("lofi-11.mp3",
             "https://raw.githubusercontent.com/yuuniji/music/main/lofi_beats/25-Atlas_by_Mozzie.mp3",
             "Atlas"),
        ]
        for filename, url, title in extra:
            if len(manifest) >= 10:
                break
            target = AUDIO / filename
            try:
                if not target.exists() or target.stat().st_size < 1000:
                    target.write_bytes(_get(url))
                manifest.append(
                    {
                        "file": f"/webapp/audio/{filename}",
                        "title": title,
                        "kb": target.stat().st_size // 1024,
                    }
                )
                print(f"  added {filename} <- {title}")
            except Exception as exc:
                print(f"  skipped {filename}: {exc}")

    import json

    (AUDIO / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n{len(manifest)} tracks, total {sum(m['kb'] for m in manifest)} KB")
    for m in manifest:
        print(f"  {m['file']}  {m['kb']}KB  {m['title']}")


if __name__ == "__main__":
    main()
