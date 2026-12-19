#!/usr/bin/env bash
# One-shot deploy helper for Railway.
#
#   ./deploy.sh <railway-project-id>
#
# It links the local folder to a Railway project and pushes the code.
set -euo pipefail

PROJECT_ID="${1:-}"
if [[ -z "$PROJECT_ID" ]]; then
  echo "Usage: $0 <railway-project-id>" >&2
  echo "Find the id with: railway list" >&2
  exit 1
fi

command -v railway >/dev/null || {
  echo "Railway CLI not found. Install it with: npm i -g @railway/cli" >&2
  exit 1
}

echo "==> Linking to Railway project $PROJECT_ID"
railway link --project "$PROJECT_ID" || railway link

echo "==> Uploading code"
railway up

cat <<'EOF'

==> Done.

Next steps in the Railway dashboard:
  1. Settings -> Networking -> Generate Domain
  2. Copy the generated https:// URL
  3. Variables -> set WEBAPP_URL to that URL (append / is NOT needed)
  4. Restart the service (the bot reads WEBAPP_URL at startup)

Then in @BotFather:
  /newapp  -> pick the bot  -> paste the https:// URL  -> pick an icon
EOF
