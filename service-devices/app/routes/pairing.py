"""
Routes pour le pairing (appairage) des appareils
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models.pairing import (
    PairingRequest,
    PairingResponse,
    PairingConfirm,
    PairingTokenResponse
)
from ..services.pairing_service import PairingService

router = APIRouter(prefix="/pairing", tags=["pairing"])


@router.post("/request", response_model=PairingResponse)
async def request_pairing(
    request: PairingRequest,
    db: Session = Depends(get_db)
):
    """
    Étape 1 du pairing: L'appareil demande un code PIN

    Flux:
    1. L'appareil envoie ses infos (device_id, nom, type)
    2. Le serveur génère un code PIN à 6 caractères
    3. L'appareil affiche ce PIN à l'utilisateur
    4. L'utilisateur entre le PIN dans l'app Jarvis
    """
    response = PairingService.create_pairing_request(db, request)
    return response


@router.post("/confirm", response_model=PairingTokenResponse)
async def confirm_pairing(
    confirm: PairingConfirm,
    db: Session = Depends(get_db)
):
    """
    Étape 2 du pairing: L'utilisateur confirme avec le code PIN

    Flux:
    1. L'utilisateur entre le code PIN dans l'app web
    2. Le serveur vérifie le PIN et lie l'appareil à l'utilisateur
    3. Un JWT device-specific est généré
    4. L'appareil utilise ce JWT pour toutes ses futures requêtes
    """
    pairing_token = PairingService.confirm_pairing(
        db,
        confirm.pin_code,
        confirm.user_id,
        confirm.profile_id
    )

    if not pairing_token:
        return PairingTokenResponse(
            status="error",
            error="Code PIN invalide ou expiré"
        )

    return PairingTokenResponse(
        status="success",
        data=pairing_token
    )


@router.get("/status/{device_id}")
async def get_pairing_status(
    device_id: str,
    db: Session = Depends(get_db)
):
    """
    Vérifie le statut du pairing d'un appareil

    Utilisé par le client pour vérifier si le pairing a été confirmé
    par l'utilisateur (polling pendant l'attente du code PIN).

    Returns:
        - is_paired: True si l'appareil est appairé
        - device_token: Token JWT si appairé, None sinon
    """
    from ..database import DeviceDB

    device = db.query(DeviceDB).filter(DeviceDB.device_id == device_id).first()

    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appareil non trouvé"
        )

    return {
        "status": "success",
        "data": {
            "is_paired": device.is_paired,
            "device_token": device.device_token if device.is_paired else None,
            "user_id": device.user_id if device.is_paired else None,
            "profile_id": device.profile_id if device.is_paired else None
        }
    }


@router.post("/revoke/{device_id}")
async def revoke_pairing(
    device_id: str,
    db: Session = Depends(get_db)
):
    """
    Révoque le pairing d'un appareil

    L'appareil devra être ré-appairé pour fonctionner à nouveau.
    """
    success = PairingService.revoke_device(db, device_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appareil non trouvé"
        )

    return {"status": "success", "message": "Pairing révoqué"}
