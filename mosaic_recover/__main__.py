"""Allow `python -m mosaic_recover ...` as an alias for `python -m mosaic_recover.cli ...`."""
import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
