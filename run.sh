#!/usr/bin/env bash
# Launch Warch from a source checkout.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
exec python -m warch "$@"
