"""Regenerate webapp/preview.html from webapp/index.html.

The preview page is the real app with a fake ``window.Telegram`` object, so
it can be opened in a browser without Telegram.  Generating it from
``index.html`` keeps the two files from drifting apart.

Usage:  python -m tests.build_preview [telegram_id] [username]
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.core.config import settings  # noqa: E402
from tests.make_init_data import build_init_data  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
INDEX = BASE / "webapp" / "index.html"
PREVIEW = BASE / "webapp" / "preview.html"

FAKE_TELEGRAM = """
<!-- Local preview harness: fakes the Telegram WebApp object so the real
     web app can be opened in a normal browser.  Regenerate with:
     python -m tests.build_preview <telegram_id> <username>
-->
<script>
  window.Telegram = {
    WebApp: {
      initData: "__INIT_DATA__",
      ready() {}, expand() {}, close() {},
      setHeaderColor() {}, setBackgroundColor() {},
      enableClosingConfirmation() {},
      HapticFeedback: { selectionChanged() {}, impactOccurred() {}, notificationOccurred() {} },
      BackButton: { show() {}, hide() {} },
      openInvoice() { alert('Telegram invoice (preview mode)'); },
      showAlert(msg) { alert(msg); },
      showConfirm() { return true; },
      openLink(url) { window.open(url, '_blank'); },
      onEvent() {}, offEvent() {},
      colorScheme: 'dark', themeParams: {}, platform: 'unknown',
      version: '7.0', isExpanded: true, viewportHeight: 800, viewportStableHeight: 800,
    }
  };
</script>
"""


def main() -> None:
    token = os.environ.get("BOT_TOKEN") or settings.BOT_TOKEN
    if not token:
        print("BOT_TOKEN is empty", file=sys.stderr)
        sys.exit(1)

    tg_id = (
        int(sys.argv[1])
        if len(sys.argv) > 1
        else (settings.admin_ids[0] if settings.admin_ids else 777000111)
    )
    username = sys.argv[2] if len(sys.argv) > 2 else "preview_user"

    html = INDEX.read_text(encoding="utf-8")
    init_data = build_init_data(
        token, {"id": tg_id, "username": username, "first_name": "Preview"}
    )

    # The fake Telegram object has to be defined before the app scripts run.
    marker = '<script src="/webapp/js/api.js"></script>'
    if marker not in html:
        print("could not find the api.js script tag in index.html", file=sys.stderr)
        sys.exit(1)
    html = html.replace(marker, FAKE_TELEGRAM + marker, 1)
    html = html.replace("__INIT_DATA__", init_data)

    PREVIEW.write_text(html, encoding="utf-8")
    print(f"preview.html regenerated from index.html (initData for {username}/{tg_id})")


if __name__ == "__main__":
    main()
