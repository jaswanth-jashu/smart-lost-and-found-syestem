#!/usr/bin/env sh
cd "$(dirname "$0")"
. .venv/bin/activate
python run_web.py
