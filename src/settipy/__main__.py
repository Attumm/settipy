"""Command-line entry point for ``python -m settipy``."""
import sys

from .core import run_cli

if __name__ == "__main__":
    sys.exit(run_cli())
