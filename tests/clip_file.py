"""Put a file on the Windows clipboard as a drop list.

Telegram Desktop pastes a file when the clipboard holds one, so this is how
the BotFather photo gets uploaded.

Run:  python -m tests.clip_file <path>
"""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

CF_HDROP = 15
GMEM_MOVEABLE = 0x0002
GMEM_ZEROINIT = 0x0040


class DROPFILES(ctypes.Structure):
    """The header Windows expects in front of the file list."""

    _fields_ = [
        ("pFiles", wintypes.DWORD),
        ("fWide", wintypes.BOOL),
        ("pt", wintypes.POINT),
        ("fNC", wintypes.BOOL),
        ("fContents", wintypes.BOOL),
    ]


def put_file_on_clipboard(path: str) -> None:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    # Without this the handles come back as 32-bit ints and get truncated.
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]

    # A DROPFILES structure followed by the double-null terminated path.
    data = path.encode("utf-16-le") + b"\x00\x00"
    size = 20 + len(data)

    handle = kernel32.GlobalAlloc(GMEM_MOVEABLE | GMEM_ZEROINIT, size)
    if not handle:
        raise OSError("GlobalAlloc failed")
    locked = kernel32.GlobalLock(handle)
    if not locked:
        raise OSError("GlobalLock failed")

    header = DROPFILES(20, True, wintypes.POINT(0, 0), False, True)
    ctypes.memmove(locked, ctypes.byref(header), 20)
    ctypes.memmove(locked + 20, data, len(data))

    kernel32.GlobalUnlock(handle)

    if not user32.OpenClipboard(None):
        raise OSError("OpenClipboard failed")
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(CF_HDROP, handle):
            raise OSError("SetClipboardData failed")
    finally:
        user32.CloseClipboard()


def main() -> None:
    if len(sys.argv) < 2:
        print("usage: python -m tests.clip_file <path>", file=sys.stderr)
        sys.exit(2)
    target = Path(sys.argv[1]).resolve()
    if not target.exists():
        print(f"no such file: {target}", file=sys.stderr)
        sys.exit(2)
    put_file_on_clipboard(str(target))
    print(f"copied to the clipboard: {target}")


if __name__ == "__main__":
    main()
