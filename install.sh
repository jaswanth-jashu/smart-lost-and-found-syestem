#!/usr/bin/env sh
# Installs the Smart Lost and Found System on macOS / Linux.
set -e
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "Install Python 3.10+ first: https://www.python.org/downloads/"; exit 1; }
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
echo
echo "Installation finished."
echo "  Website : ./start_web.sh   (open http://127.0.0.1:5000)"
echo "  Desktop : ./start_desktop.sh"
