#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ -z "${ISAAC_PYTHON:-}" ]]; then
    if [[ -n "${ISAAC_ENV:-}" ]]; then
        ISAAC_PYTHON="$ISAAC_ENV/bin/python"
    elif [[ -n "${VIRTUAL_ENV:-}" || -n "${CONDA_PREFIX:-}" ]]; then
        ISAAC_PYTHON=python
    elif [[ -x "$HOME/miniconda3/envs/isaacsim-5.1/bin/python" ]]; then
        ISAAC_PYTHON="$HOME/miniconda3/envs/isaacsim-5.1/bin/python"
    else
        ISAAC_PYTHON=python3
    fi
fi
if ! command -v "$ISAAC_PYTHON" >/dev/null; then
    echo "Isaac Sim Python을 찾지 못했습니다. ISAAC_PYTHON을 지정하세요: $ISAAC_PYTHON" >&2
    exit 2
fi
export DISPLAY="${DISPLAY:-:0}"

exec "$ISAAC_PYTHON" -u "$SCRIPT_DIR/teleop_standalone.py"
