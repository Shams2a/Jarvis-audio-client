"""
Modèles pour le système de pairing (appairage)
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class PairingRequest(BaseModel):
    """Requête pour initier un pairing"""
    device_id: str = Field(..., description="UUID de l'appareil")
    device_name: str = Field(..., description="Nom de l'appareil")
    device_type: str
    manufacturer: Optional[str] = None
    model: Optional[str] = None


class PairingResponse(BaseModel):
    """Réponse après demande de pairing"""
    status: str = "success"
    pin_code: Optional[str] = None  # Code PIN à 6 caractères
    expires_in: Optional[int] = None  # Secondes avant expiration
    error: Optional[str] = None


class PairingConfirm(BaseModel):
    """Confirmation du pairing avec code PIN"""
    pin_code: str = Field(..., min_length=6, max_length=6)
    user_id: int
    profile_id: int


class PairingToken(BaseModel):
    """Token JWT pour l'appareil après pairing réussi"""
    device_id: str
    device_token: str  # JWT spécifique à l'appareil
    expires_at: datetime


class PairingTokenResponse(BaseModel):
    """Réponse avec le token d'appareil"""
    status: str = "success"
    data: Optional[PairingToken] = None
    error: Optional[str] = None
