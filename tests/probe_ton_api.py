"""Probe the public TON APIs for the right transactions endpoint.

Run:  python -m tests.probe_ton_api
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

WALLET = "UQAUhd7_xqX1M8ybng3_6NEUH79tAZpHOa8Y6Agkzn9Z74U2"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def get(url: str):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read())


def main() -> None:
    candidates = [
        ("v2 accounts", f"https://tonapi.io/v2/accounts/{WALLET}"),
        ("v2 tx", f"https://tonapi.io/v2/accounts/{WALLET}/transactions?limit=5"),
        ("v2 events", f"https://tonapi.io/v2/accounts/{WALLET}/events?limit=5"),
        ("v1 tx", f"https://tonapi.io/v1/accounts/{WALLET}/transactions?limit=5"),
        ("toncenter", f"https://toncenter.com/api/v3/account?address={WALLET}"),
    ]
    for name, url in candidates:
        try:
            data = get(url)
            if isinstance(data, dict):
                keys = list(data.keys())
                print(f"{name:14} OK   keys={keys[:6]}")
                if "transactions" in data:
                    txs = data["transactions"]
                    print(f"               transactions={len(txs)}")
                    if txs:
                        tx = txs[0]
                        print("               sample:", json.dumps(tx, ensure_ascii=False)[:400])
            else:
                print(f"{name:14} OK   list len={len(data)}")
        except Exception as exc:
            print(f"{name:14} ERR {exc}")


if __name__ == "__main__":
    main()
