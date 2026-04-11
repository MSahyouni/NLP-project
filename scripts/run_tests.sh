#!/bin/bash
# Run tests

set -e

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_DIR="$ROOT_DIR/.venv"
VENV_PYTHON="$VENV_DIR/bin/python"

echo "🧪 Running tests..."

if [ ! -d "$VENV_DIR" ]; then
	echo "🐍 Creating .venv for test execution..."
	python3 -m venv "$VENV_DIR"
fi

"$VENV_PYTHON" -m pip install --upgrade pip
"$VENV_PYTHON" -m pip install -r "$ROOT_DIR/apps/api/requirements.txt"

# Backend tests
echo "Testing backend..."
"$VENV_PYTHON" -m pytest "$ROOT_DIR/apps/api/tests" -v --cov="$ROOT_DIR/apps/api"

echo "✨ Tests complete!"
