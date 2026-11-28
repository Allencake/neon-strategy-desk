#!/usr/bin/env bash
# Create a local virtualenv, install this repo, and run one synthetic demo.
# The demo does not call a model and does not connect to an exchange.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
  echo "需要 Python 3.10 或更高版本。" >&2
  exit 1
fi

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m neon_desk run --demo

echo
echo "Wrote runs/latest.json from a synthetic local demo. Not live performance."
echo "演示结果写在 runs/latest.json。这是合成行情上的一次本地计算，不是实盘业绩。"
echo "Dashboard: python -m neon_desk dashboard"
echo "Open http://127.0.0.1:8765"

if [[ "${1:-}" == "--serve" ]]; then
  exec python -m neon_desk dashboard
fi
