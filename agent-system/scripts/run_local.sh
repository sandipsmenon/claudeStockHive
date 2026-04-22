#!/usr/bin/env bash
# Thin wrapper — prefer using ./stockhive.sh <TICKER> from the repo root.
# This script is kept for backwards compatibility.
#
# Usage: bash agent-system/scripts/run_local.sh <TICKER> [--no-telegram]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"

exec bash "$REPO_ROOT/stockhive.sh" "$@"
