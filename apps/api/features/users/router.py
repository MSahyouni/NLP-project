"""Users feature router."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/profile")
async def get_profile():
    """Get user profile."""
    return {"id": "user123", "email": "user@example.com"}


@router.put("/profile")
async def update_profile(name: str, email: str):
    """Update user profile."""
    return {"status": "updated"}
