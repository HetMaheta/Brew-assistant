#!/usr/bin/env bash
# One-time setup on macOS / Linux:  bash setup.sh
set -e
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
echo
echo "Setup done. Open the file .env and paste ONE API key (see docs/GET_API_KEY.md). Then run: bash start.sh"
