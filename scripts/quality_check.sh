#!/bin/bash
set -e
source .venv_dev/bin/activate

# Type Check
# python -m mypy

# Doctype Check
# darglint src/settipy/

# Multiple linters
python -m pylama -i E501,E231 src

# Unit tests
python -m unittest discover -s tests

# Docstring Check
# pydocstyle src/settipy/

deactivate
