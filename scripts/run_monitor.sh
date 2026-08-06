#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MONITOR_PYTHON="${MONITOR_PYTHON:-python3}"

exec "$MONITOR_PYTHON" -u "$SCRIPT_DIR/monitor_motor_angles.py"
