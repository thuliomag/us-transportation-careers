#!/bin/bash
# Reads, from this computer, the employers whose websites refuse visits from GitHub's servers.
cd "$(dirname "$0")" || exit 1
command -v python3 >/dev/null || { echo "Python is not installed. Get it at https://www.python.org/downloads/"; read -r; exit 1; }
echo "Preparing (only slow the first time)..."
python3 -m venv .venv && . .venv/bin/activate && pip install -q --disable-pip-version-check requests beautifulsoup4 playwright && playwright install chromium || { echo "The preparation failed. Check the internet connection."; read -r; exit 1; }
echo "Reading the employers that GitHub could not read. This can take 20 to 40 minutes. Leave this window open."
python -m pipeline.run --failed
echo
echo 'Done. Now open GitHub Desktop, write a short summary, press "Commit to main" and then "Push origin".'
echo "The website updates about a minute later."
read -r
