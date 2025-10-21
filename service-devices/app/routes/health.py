"""
Routes de santé du service
"""
from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health_check():
    """Endpoint de santé"""
    return {"status": "healthy", "service": "service-devices"}
