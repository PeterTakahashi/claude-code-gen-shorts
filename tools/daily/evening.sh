#!/bin/bash
# Daily EVENING job (cron, 18:00): upload everything today's generate produced
# (recorded in daily/state/pending_upload.txt) to each channel, public.
set -uo pipefail
REPO=/Users/apple/dev/claude-code/claude-code-gen-shorts
cd "$REPO" || exit 1

DATE=$(date +%F)
mkdir -p daily/logs daily/state
LOG="daily/logs/evening_${DATE}.log"
exec >>"$LOG" 2>&1
echo "================ EVENING UPLOAD $(date) ================"

export PATH="/Users/apple/.local/bin:/Users/apple/.nvm/versions/node/v22.20.0/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export HOME="/Users/apple"
if [ -f .env ]; then set -a; . ./.env; set +a; fi

.venv/bin/python tools/daily/evening_upload.py "$DATE"
echo "================ EVENING DONE $(date) ================"
