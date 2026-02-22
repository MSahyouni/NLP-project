"""Auth feature router."""

from fastapi import APIRouter

router = APIRouter()


@router.post("/login")
async def login(username: str, password: str):
    """Login endpoint."""
    return {"token": "jwt-token-here"}


@router.post("/logout")
async def logout():
    """Logout endpoint."""
    return {"status": "logged out"}
