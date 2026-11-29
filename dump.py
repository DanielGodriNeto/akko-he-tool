"""Thin wrapper: same as `python -m akko dump`. Read-only."""

import sys

from akko.cli import main

if __name__ == "__main__":
    sys.exit(main(["dump", *sys.argv[1:]]))
