"""Shrink the audio files.

The playlist ships inside the web app, so every kilobyte is uploaded on each
deploy.  128 kbps mono is plenty for background music and cuts the folder
from ~40 MB to ~8 MB, which keeps the Railway deploy fast.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

AUDIO = Path(__file__).resolve().parent.parent / "webapp" / "audio"

# A full ffmpeg build is not always on PATH, so try the usual places too.
CANDIDATES = [
    "ffmpeg",
    r"C:\Users\user\AppData\Local\com.soundcloud.desktop\ffmpeg\ffmpeg.exe",
    r"C:\Program Files (x86)\Steam\steamapps\common\Wallpaper Alive\config_service\resources\app\ffmpeg\ffmpeg.exe",
]

BITRATE = "64k"
# Background music does not need a full song, two minutes is plenty.
LENGTH = "02:00"


def find_ffmpeg() -> str:
    for cand in CANDIDATES:
        try:
            subprocess.run([cand, "-version"], capture_output=True, timeout=30)
            return cand
        except (OSError, subprocess.SubprocessError):
            continue
    raise SystemExit("ffmpeg not found")


def main() -> None:
    ffmpeg = find_ffmpeg()
    files = sorted(AUDIO.glob("*.mp3"))
    if not files:
        print("no mp3 files to compress")
        return

    print(f"using {ffmpeg}")
    before = sum(f.stat().st_size for f in files)
    for path in files:
        tmp = path.with_suffix(".tmp.mp3")
        cmd = [
            ffmpeg, "-y", "-loglevel", "error",
            "-i", str(path),
            "-t", LENGTH,
            "-vn", "-ac", "1", "-b:a", BITRATE,
            "-map_metadata", "-1",
            str(tmp),
        ]
        subprocess.run(cmd, check=True, timeout=300)
        if tmp.stat().st_size < path.stat().st_size:
            tmp.replace(path)
        else:
            tmp.unlink(missing_ok=True)
        print(f"  {path.name}: {path.stat().st_size // 1024} KB")

    after = sum(f.stat().st_size for f in files)
    print(f"\n{before // 1024 // 1024} MB -> {after // 1024 // 1024} MB")

    # The manifest carries the file sizes, so they have to be refreshed.
    from tests.fetch_music import refresh_manifest

    refresh_manifest()


if __name__ == "__main__":
    main()
