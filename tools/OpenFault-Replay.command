#!/bin/zsh
# Local replay only. Never connect to a board or Bluetooth peripheral.
set -eu
cd "${0:A:h}/.."
exec .venv/bin/python tools/ble_dashboard.py --latest --port 0 --open
