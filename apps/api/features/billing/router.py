"""Billing feature router."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/usage")
async def get_usage():
    """Get usage statistics."""
    return {"requests": 1500, "tokens": 50000}


@router.get("/invoices")
async def get_invoices():
    """Get user invoices."""
    return {"invoices": []}
