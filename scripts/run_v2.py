#!/usr/bin/env python3
"""CLI entrypoint for v2 pipeline."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from preference_testing.v2.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
