"""Thin wrapper: same as `python -m akko dump`. Read-only."""

import sys

from akko.dump import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
