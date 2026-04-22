#!/usr/bin/env bash
# ============================================================
#  StockHive — standalone single-stock analyser
#
#  Usage:
#    ./stockhive.sh <TICKER>               analyse a stock
#    ./stockhive.sh <TICKER> --no-telegram skip Telegram output
#    ./stockhive.sh --help                 show this message
#
#  Examples:
#    ./stockhive.sh AAPL
#    ./stockhive.sh NVDA --no-telegram
#    ./stockhive.sh MSFT
# ============================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AGENT_DIR="$REPO_ROOT/agent-system"
ENV_FILE="$AGENT_DIR/config/.env"
VENV_DIR="$REPO_ROOT/.venv"
REQUIREMENTS="$REPO_ROOT/requirements.txt"

# ── Help ──────────────────────────────────────────────────────────────────────
if [[ "${1:-}" == "--help" || -z "${1:-}" ]]; then
    cat <<EOF

StockHive — single-stock analysis tool

USAGE
  ./stockhive.sh <TICKER> [--no-telegram]

ARGUMENTS
  TICKER          Stock symbol to analyse, e.g. AAPL, NVDA, TSLA

OPTIONS
  --no-telegram   Disable Telegram publishing for this run
  --help          Show this message

EXAMPLES
  ./stockhive.sh AAPL
  ./stockhive.sh NVDA --no-telegram
  ./stockhive.sh MSFT

CONFIGURATION
  Edit $ENV_FILE to set API keys:

    ALPHA_VANTAGE_API_KEY   Price data for technical analysis (alphavantage.co)
                            Free tier: 25 req/day.  Leave blank → uses yfinance.

    NEWS_API_KEY            News headline sentiment (newsapi.org)
                            Free tier: 100 req/day.  Leave blank → neutral sentiment.

    TELEGRAM_BOT_TOKEN  \
                         →  Optional: send report to a Telegram chat
    TELEGRAM_CHAT_ID    /

OUTPUT
  Report is always printed to console and saved to agent-system/logs/.
EOF
    exit 0
fi

TICKER="${1}"
shift  # remove ticker from args so remaining flags can be checked

# ── Python check ──────────────────────────────────────────────────────────────
PYTHON=$(command -v python3 2>/dev/null || true)
if [[ -z "$PYTHON" ]]; then
    echo "ERROR: python3 not found. Install Python 3.9+ and re-run."
    exit 1
fi
echo "Using $(${PYTHON} --version)  (${PYTHON})"

# ── Virtual environment ───────────────────────────────────────────────────────
if [[ ! -f "$VENV_DIR/bin/activate" ]]; then
    echo "Creating virtual environment at $VENV_DIR ..."
    "$PYTHON" -m venv "$VENV_DIR"
fi
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
PYTHON="$VENV_DIR/bin/python"

# ── Install / upgrade dependencies ───────────────────────────────────────────
echo "Checking dependencies ..."
"$PYTHON" -m pip install --quiet --upgrade pip
"$PYTHON" -m pip install --quiet -r "$REQUIREMENTS"

# ── Load environment ──────────────────────────────────────────────────────────
if [[ -f "$ENV_FILE" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$ENV_FILE"
    set +a
else
    echo "WARN: $ENV_FILE not found — running with defaults."
fi

# ── Handle remaining flags ────────────────────────────────────────────────────
for arg in "$@"; do
    if [[ "$arg" == "--no-telegram" ]]; then
        unset TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID
        echo "Telegram publishing disabled."
    fi
done

# ── Log setup ─────────────────────────────────────────────────────────────────
LOG_DIR="$AGENT_DIR/logs"
mkdir -p "$LOG_DIR"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
RUN_LOG="$LOG_DIR/run_${TICKER}_${TIMESTAMP}.log"

echo ""
echo "Starting StockHive analysis for ${TICKER} at $(date)"
echo "Run log: $RUN_LOG"
echo ""

# ── Run ───────────────────────────────────────────────────────────────────────
cd "$AGENT_DIR"
"$PYTHON" orchestrator.py "$TICKER" 2>&1 | tee "$RUN_LOG"

echo ""
echo "Finished at $(date)"
