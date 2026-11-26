#!/usr/bin/env bash
# DayZConfigMaster — one-click launcher (Linux & macOS)
#
# First run: creates ./.venv and installs dependencies automatically.
# Every run afterwards: just launches. Nothing to remember.
#
#   ./start.sh            -> open the GUI
#   ./start.sh cli ...    -> run the CLI  (e.g. ./start.sh cli instance drift -i 1)
#   ./start.sh test       -> run the test suite
set -euo pipefail
cd "$(dirname "$0")"

VENV=".venv"
PY="$VENV/bin/python"

# Pick a Python 3.10+ interpreter for (re)creating the venv.
find_python() {
    for cand in python3.13 python3.12 python3.11 python3.10 python3 python; do
        if command -v "$cand" >/dev/null 2>&1 && \
           "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then
            echo "$cand"; return 0
        fi
    done
    return 1
}

ensure_venv() {
    if [ ! -x "$PY" ]; then
        echo "First run: setting up the virtual environment (one time, ~1 min)..."
        PYBOOT="$(find_python || true)"
        if [ -z "${PYBOOT:-}" ]; then
            echo "ERROR: Python 3.10+ is required but was not found." >&2
            echo "  Ubuntu/Debian: sudo apt install python3 python3-venv" >&2
            echo "  Fedora:        sudo dnf install python3" >&2
            echo "  macOS:         brew install python   (or: xcode-select --install)" >&2
            exit 1
        fi
        "$PYBOOT" -m venv "$VENV" || {
            echo "ERROR: could not create the venv. On Debian/Ubuntu install python3-venv:" >&2
            echo "  sudo apt install python3-venv" >&2
            exit 1
        }
        "$PY" -m pip install --quiet --upgrade pip
        "$PY" -m pip install --quiet -e .
        echo "Setup complete."
    fi
}

cmd="${1:-gui}"
[ $# -gt 0 ] && shift || true

case "$cmd" in
    gui|"")
        ensure_venv
        # Tkinter ships with system Python on Linux; guide the user if it's missing.
        if ! "$PY" -c 'import tkinter' 2>/dev/null; then
            echo "ERROR: the tkinter module is missing from $PY." >&2
            echo "  Ubuntu/Debian: sudo apt install python3-tk" >&2
            echo "  Fedora:        sudo dnf install python3-tkinter" >&2
            echo "  macOS:         brew install python-tk" >&2
            exit 1
        fi
        exec "$PY" main.py
        ;;
    cli)
        ensure_venv
        exec "$PY" -m dayzconfigmaster "$@"
        ;;
    test)
        ensure_venv
        "$PY" -m pip install --quiet -e '.[dev]'
        exec "$PY" -m pytest -q
        ;;
    *)
        echo "usage: ./start.sh [gui|cli ...|test]" >&2
        exit 2
        ;;
esac
