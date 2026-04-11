"""
Virtual environment guard for script entry points.

Use require_venv() at the start of scripts that must run inside a Python venv.
"""

from __future__ import annotations

import os
import sys


def is_in_virtualenv() -> bool:
    """Return True when running inside any Python virtual environment."""
    if os.environ.get("VIRTUAL_ENV"):
        return True

    base_prefix = getattr(sys, "base_prefix", sys.prefix)
    real_prefix = getattr(sys, "real_prefix", None)
    return bool(real_prefix) or (sys.prefix != base_prefix)


def require_venv() -> None:
    """Exit with a clear message if script is not running inside a venv."""
    if is_in_virtualenv():
        return

    script_name = os.path.basename(sys.argv[0]) if sys.argv else "script"
    print(f"ERROR: {script_name} must run inside a Python virtual environment (.venv).")
    print("Windows:")
    print("  if (!(Test-Path .venv)) { python -m venv .venv }")
    print("  .\\.venv\\Scripts\\python " + " ".join(sys.argv))
    print("Linux/macOS:")
    print("  [ -d .venv ] || python3 -m venv .venv")
    print("  ./.venv/bin/python " + " ".join(sys.argv))
    raise SystemExit(2)
