"""Entry point when executing `python -m word2epub` or standalone."""

import sys

try:
    from word2epub.cli import main
except (ImportError, ValueError):
    from cli import main

if __name__ == "__main__":
    sys.exit(main())

