#!/usr/bin/env python3
"""Entry point: python advisor.py <command>  (see advisor/cli.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from advisor.cli import main

if __name__ == "__main__":
    sys.exit(main())
