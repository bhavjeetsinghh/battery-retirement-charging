#!/usr/bin/env bash
# Reproduces every number, table and figure of the paper (about 5 minutes).
set -euo pipefail
cd "$(dirname "$0")/src"
python battery.py ../data ../results
python figs7.py ../data ../results ../figures
