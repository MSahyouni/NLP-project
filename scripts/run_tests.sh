#!/bin/bash
# Run tests

echo "🧪 Running tests..."

# Backend tests
echo "Testing backend..."
cd apps/api
python -m pytest tests/ -v --cov=.
cd ../..

echo "✨ Tests complete!"
