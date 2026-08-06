#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ISAAC_PYTHON="${ISAAC_PYTHON:-/home/iy/miniconda3/envs/isaacsim-5.1/bin/python}"
export DISPLAY="${DISPLAY:-:0}"

exec "$ISAAC_PYTHON" -u "$SCRIPT_DIR/teleop_standalone.py"
