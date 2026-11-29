"""Entry point: python -m akko <command>."""

import sys

from akko.cli import main

sys.exit(main(sys.argv[1:]))
