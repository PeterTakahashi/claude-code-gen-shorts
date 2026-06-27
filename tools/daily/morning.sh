#!/bin/bash
# Daily MORNING job (cron): author 3 fresh TOP5 per channel via headless Claude,
# then generate every new toplist short via Envato. Designed to run from cron's
# minimal environment, so it sets up PATH / secrets explicitly.
set -uo pipefail
REPO=/Users/apple/dev/claude-code/claude-code-gen-shorts
cd "$REPO" || exit 1

DATE=$(date +%F)
mkdir -p daily/logs daily/state
LOG="daily/logs/morning_${DATE}.log"
exec >>"$LOG" 2>&1
echo "================ MORNING RUN $(date) ================"

# --- environment (cron has almost none) ---
export PATH="/Users/apple/.local/bin:/Users/apple/.nvm/versions/node/v22.20.0/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export HOME="/Users/apple"
# repo API keys (ElevenLabs SFX, etc.)
if [ -f .env ]; then set -a; . ./.env; set +a; fi
# ANTHROPIC_API_KEY lives in ~/.zshrc (not .env); extract without duplicating the secret
AK=$(grep -E '^[[:space:]]*export[[:space:]]+ANTHROPIC_API_KEY=' "$HOME/.zshrc" 2>/dev/null | tail -1 | sed -E 's/.*ANTHROPIC_API_KEY=//; s/^["'"'"']//; s/["'"'"']$//')
[ -n "$AK" ] && export ANTHROPIC_API_KEY="$AK"
export AGENT_BROWSER_ARGS="--profile-directory=Profile 1"

# keep the Mac awake for the whole (multi-hour) run; dies with this script
caffeinate -ims -w $$ &

# --- ensure Irodori TTS server is up (port 10104) ---
if ! curl -s --max-time 5 http://127.0.0.1:10104/health >/dev/null 2>&1; then
  echo "[morning] Irodori down — starting"
  ( cd tools/irodori-tts && nohup bash start.sh >/dev/null 2>&1 & )
  for _ in $(seq 1 30); do
    sleep 10
    curl -s --max-time 5 http://127.0.0.1:10104/health >/dev/null 2>&1 && break
  done
fi

# --- author 3 fresh shorts per channel, in parallel (headless Claude) ---
TMPL="tools/daily/author_template.md"
CHANNELS=(
  "animals|animals|動物の知能・身体能力・生態・寿命・珍しい生き物などの動物雑学"
  "astronomy|astro|惑星・恒星・銀河・ブラックホール・系外惑星・衛星などの宇宙の雑学"
  "japan_praise|jp|外国人が驚く日本の技術・伝統文化・食・サービス・日常マナー"
  "math|math|定数・数式・図形・確率・巨大数・未解決問題など数学の面白さ"
  "physics_anime|physics|力・光・音・時間・電気・自然現象など身近で驚きの物理"
  "sports_legends|sports|世界記録・五輪名場面・規格外の身体能力・大逆転劇"
  "love_psych|love|恋愛心理・モテ・第一印象・脈あり・長続きするカップル"
  "mens_love|menslove|男性向けの恋愛行動・モテ・第一印象・会話・清潔感"
)
for spec in "${CHANNELS[@]}"; do
  proj="${spec%%|*}"; rest="${spec#*|}"; prefix="${rest%%|*}"; theme="${rest#*|}"
  prompt=$(sed -e "s/__PROJ__/${proj}/g" -e "s/__PREFIX__/${prefix}/g" -e "s/__THEME__/${theme}/g" "$TMPL")
  echo "[morning] authoring ${proj}…"
  claude -p "$prompt" --dangerously-skip-permissions --max-turns 40 \
    >>"daily/logs/author_${proj}_${DATE}.log" 2>&1 &
done
wait
echo "[morning] authoring complete $(date)"

# --- generate everything new (records successes to daily/state/pending_upload.txt) ---
.venv/bin/python tools/daily/generate_today.py
echo "================ MORNING RUN DONE $(date) ================"
