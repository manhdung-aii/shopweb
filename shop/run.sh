#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 -c "import flask, qrcode" 2>/dev/null || pip3 install -r requirements.txt
python3 web.py
