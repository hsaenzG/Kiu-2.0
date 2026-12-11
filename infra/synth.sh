#!/usr/bin/env bash
# Wrapper para cdk synth desde paths con espacios.
# Uso: ./synth.sh [cdk synth args...]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="$SCRIPT_DIR/../.venv/bin/python"

cdk synth --all --app "$VENV_PYTHON app.py" "$@"
