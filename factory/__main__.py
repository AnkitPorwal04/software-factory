"""python -m factory ... is the same as the `factory` command."""
import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
