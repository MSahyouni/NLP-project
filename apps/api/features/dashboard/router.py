"""Dashboard feature router."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/stats")
async def get_stats():
    """Get dashboard statistics."""
    return {
        "users": 100,
        "conversations": 5000,
        "documents": 10000
    }


@router.get("/recent")
async def get_recent():
    """Get recent activity."""
    return {"items": []}
