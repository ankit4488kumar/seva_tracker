#!/usr/bin/env bash
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
# 1. Load satsangis.csv into the database (asks for the branch name). Stop if it fails.
python import_satsangis.py "$@" || exit 1
# 2. Start the app.
python app.py
