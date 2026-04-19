#!/usr/bin/env bash
# Run the StockHive pipeline locally.
# Usage: ./agent-system/scripts/run_local.sh [--no-telegram]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AGENT_DIR="$(dirname "$SCRIPT_DIR")"
REPO_ROOT="$(dirname "$AGENT_DIR")"

# Load env
if [[ -f "$AGENT_DIR/config/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$AGENT_DIR/config/.env"
    set +a
fi

# Disable Telegram publishing when --no-telegram is passed
if [[ "${1:-}" == "--no-telegram" ]]; then
    unset TELEGRAM_BOT_TOKEN
    unset TELEGRAM_CHAT_ID
fi

# Verify Python
PYTHON=$(command -v python3 || true)
if [[ -z "$PYTHON" ]]; then
    echo "ERROR: python3 not found.  Install Python 3.9+ and re-run."
    exit 1
fi

# Optional: activate virtual environment if present
if [[ -f "$REPO_ROOT/venv/bin/activate" ]]; then
    # shellcheck disable=SC1091
    source "$REPO_ROOT/venv/bin/activate"
elif [[ -f "$REPO_ROOT/.venv/bin/activate" ]]; then
    # shellcheck disable=SC1091
    source "$REPO_ROOT/.venv/bin/activate"
fi

# Log directory
LOG_DIR="$AGENT_DIR/logs"
mkdir -p "$LOG_DIR"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
LOG_FILE="$LOG_DIR/run_${TIMESTAMP}.log"

echo "Starting StockHive at $(date)" | tee "$LOG_FILE"
cd "$AGENT_DIR"
"$PYTHON" orchestrator.py 2>&1 | tee -a "$LOG_FILE"
echo "Finished at $(date)" | tee -a "$LOG_FILE"
