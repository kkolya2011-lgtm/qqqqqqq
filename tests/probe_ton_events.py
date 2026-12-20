"""Inspect the shape of a tonapi.io account event.

Run:  python -m tests.probe_ton_events
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

WALLET = "UQAUhd7_xqX1M8ybng3_6NEUH79tAZpHOa8Y6Agkzn9Z74U2"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def main() -> None:
    url = f"https://tonapi.io/v2/accounts/{WALLET}/events?limit=5"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read())

    events = data.get("events", [])
    print(f"events: {len(events)}")
    for ev in events[:2]:
        print(json.dumps(ev, ensure_ascii=False, indent=2)[:1200])
        print("---")


if __name__ == "__main__":
    main()
