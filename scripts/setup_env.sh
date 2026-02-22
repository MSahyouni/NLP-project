#!/bin/bash
# Setup environment

set -e

echo "🚀 Setting up NLP Project..."

# Create .env files if they don't exist
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "✅ Created .env file from .env.example"
fi

if [ ! -f "apps/web/.env.local" ]; then
    cp apps/web/.env.example apps/web/.env.local
    echo "✅ Created apps/web/.env.local"
fi

# Create data directories
mkdir -p data/{cache,embeddings,vectordb}
echo "✅ Created data directories"

# Install dependencies
echo "📦 Installing dependencies..."
cd apps/web && npm install && cd ../..
echo "✅ Frontend dependencies installed"

pip install -r apps/api/requirements.txt
echo "✅ Backend dependencies installed"

echo "✨ Setup complete!"
echo "To start the project, run: docker-compose up -d"
