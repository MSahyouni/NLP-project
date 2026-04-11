"""
Check UI assets for basic integrity.

- Parses ui/index.html for <script src="..."> tags
- Ensures local /js/*.js targets exist on disk
- Runs `node --check` on each JS file (syntax check)
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path


API_DIR = str(Path(__file__).resolve().parents[1])
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from scripts.venv_guard import require_venv

require_venv()


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "ui" / "index.html"
JS_DIR = ROOT / "ui" / "js"


def main() -> int:
    if not INDEX.exists():
        print(f"ERROR: Missing {INDEX}")
        return 2

    html = INDEX.read_text(encoding="utf-8", errors="replace")
    srcs = re.findall(r'<script[^>]+src="([^"]+)"', html)
    js_srcs = [s for s in srcs if s.startswith("/js/") and s.endswith(".js")]

    if not js_srcs:
        print("WARN: No /js/*.js scripts found in index.html")
        return 0

    missing = []
    for s in js_srcs:
        rel = s.removeprefix("/js/")
        p = JS_DIR / rel
        if not p.exists():
            missing.append(str(p))

    if missing:
        print("ERROR: Missing JS files referenced by index.html:")
        for m in missing:
            print(" -", m)
        return 3

    # Syntax check with Node (if available)
    try:
        subprocess.run(["node", "-v"], check=True, capture_output=True, text=True)
    except Exception as e:
        print(f"WARN: node not available; skipping JS syntax check ({e})")
        return 0

    failed = 0
    for s in js_srcs:
        rel = s.removeprefix("/js/")
        p = JS_DIR / rel
        try:
            subprocess.run(["node", "--check", str(p)], check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as e:
            failed += 1
            print(f"ERROR: JS syntax error in {p.name}")
            if e.stderr:
                print(e.stderr.strip())
            elif e.stdout:
                print(e.stdout.strip())

    if failed:
        return 4

    print(f"OK: {len(js_srcs)} JS files exist + pass node --check")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

