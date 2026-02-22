from contextlib import asynccontextmanager
from typing import AsyncGenerator


@asynccontextmanager
async def lifespan(app):
    """Lifespan context manager for FastAPI startup/shutdown."""
    # Startup
    print("🚀 Application starting up...")
    
    yield
    
    # Shutdown
    print("🛑 Application shutting down...")
