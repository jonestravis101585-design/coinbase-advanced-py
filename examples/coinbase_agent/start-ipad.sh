#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../.."
python3 -m venv .venv
.venv/bin/python -m pip --disable-pip-version-check install -r pinned_requirements.txt
exec .venv/bin/python -m examples.coinbase_agent.tablet
