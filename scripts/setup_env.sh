#!/bin/bash
# Setup environment

set -e

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_DIR="$ROOT_DIR/.venv"
VENV_PYTHON="$VENV_DIR/bin/python"

echo "🚀 Setting up NLP Project..."

echo "🐍 Ensuring Python virtual environment (.venv)..."
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
    echo "✅ Created .venv"
fi

"$VENV_PYTHON" -m pip install --upgrade pip

# Create .env files if they don't exist
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "✅ Created .env file from .env.example"
fi

# Create data directories
mkdir -p data/{cache,embeddings,vectordb}
echo "✅ Created data directories"

# Install dependencies
echo "📦 Installing dependencies..."
cd "$ROOT_DIR/apps/web" && npm install && cd "$ROOT_DIR"
echo "✅ Frontend dependencies installed"

"$VENV_PYTHON" -m pip install -r "$ROOT_DIR/apps/api/requirements.txt"
echo "✅ Backend dependencies installed"

echo "✨ Setup complete!"
echo "To start the project, run: docker-compose up -d"
