#!/bin/bash
set -e
cd "$(dirname "$0")/.."

source scripts/lib/env.sh
source scripts/lib/checks.sh
resolve_use_uv "$1"

ensure_env .venv_dev dev

source .venv_dev/bin/activate

# Type Check
python -m mypy

# Doctype Check
darglint src/settipy/

# Style checks: pycodestyle, pyflakes, mccabe (complexity limit 10)
python -m pycodestyle src/settipy
python -m pyflakes src/settipy
check_complexity src/settipy/*.py

# Unit tests
python -m unittest discover -s tests

# Security Check
bandit -r src/settipy

# Docstring Check
pydocstyle src/settipy/

deactivate
