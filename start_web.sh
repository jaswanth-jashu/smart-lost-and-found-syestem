#!/usr/bin/env sh
cd "$(dirname "$0")"
[ -f .venv/bin/activate ] && . .venv/bin/activate
python3 run_web.py || python run_web.py
