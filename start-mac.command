#!/bin/bash
cd "$(dirname "$0")"
if [ ! -f .venv/ready ]; then python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/playwright install chromium && touch .venv/ready || { echo "Installation did not finish. Install Python 3.12 from python.org, check your connection and run this again."; exit 1; }; fi
export ENABLE_SCHEDULER=1 AUTO_RUN=1
(sleep 6; open http://localhost:8000 2>/dev/null || xdg-open http://localhost:8000) &
.venv/bin/python -m uvicorn backend.main:app
