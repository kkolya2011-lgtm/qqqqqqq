"""Keep the Railway container awake.

Railway's free tier sleeps a service that sees no traffic, and the next
request then waits for the container to boot again — that is what felt like
"lagging".  This script pings the public health endpoint on a schedule.

Run:  python -m tests.keepalive [url]
"""
from __future__ import annotations

import sys
import time
import urllib.request

DEFAULT_URL = "https://casino-bot-production.up.railway.app/api/health"
INTERVAL = 240  # 4 minutes — comfortably under Railway's idle timeout


def ping(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            return resp.status == 200
    except Exception:
        return False


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_URL
    print(f"keepalive -> {url} every {INTERVAL}s")
    while True:
        ok = ping(url)
        print(f"  {'ok' if ok else 'FAIL'}  {time.strftime('%H:%M:%S')}", flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
