"""
Routes pour la gestion des appareils
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..models.device import (
    DeviceCreate,
    DeviceUpdate,
    Device,
    DeviceResponse,
    DeviceListResponse,
    DeviceStatus
)
from ..services.device_manager import DeviceManager
from ..middleware.auth import require_device_authentication, optional_device_authentication

router = APIRouter(prefix="/devices", tags=["devices"])


@router.post("/register", response_model=DeviceResponse)
async def register_device(
    device_data: DeviceCreate,
    db: Session = Depends(get_db)
):
    """
    Enregistre un nouvel appareil (étape 1 avant pairing)

    L'appareil envoie ses informations et reçoit un ID.
    Il n'est pas encore appairé à un utilisateur.
    """
    device = DeviceManager.create_device(db, device_data)

    if not device:
        return DeviceResponse(
            status="error",
            error="Impossible de créer l'appareil"
        )

    return DeviceResponse(
        status="success",
        data=device
    )


@router.get("/", response_model=DeviceListResponse)
async def list_devices(
    user_id: int,
    profile_id: int,
    db: Session = Depends(get_db)
):
    """
    Liste tous les appareils d'un utilisateur/profil
    """
    devices = DeviceManager.get_user_devices(db, user_id, profile_id)

    return DeviceListResponse(
        status="success",
        data=devices
    )


@router.get("/{device_id}", response_model=DeviceResponse)
async def get_device(
    device_id: int,
    db: Session = Depends(get_db)
):
    """
    Récupère les détails d'un appareil
    """
    device = DeviceManager.get_device(db, device_id)

    if not device:
        return DeviceResponse(
            status="error",
            error="Appareil non trouvé"
        )

    return DeviceResponse(
        status="success",
        data=device
    )


@router.put("/{device_id}", response_model=DeviceResponse)
async def update_device(
    device_id: int,
    update_data: DeviceUpdate,
    db: Session = Depends(get_db)
):
    """
    Met à jour un appareil (nom, localisation, métadonnées)
    """
    device = DeviceManager.update_device(db, device_id, update_data)

    if not device:
        return DeviceResponse(
            status="error",
            error="Appareil non trouvé ou erreur de mise à jour"
        )

    return DeviceResponse(
        status="success",
        data=device
    )


@router.post("/{device_uuid}/heartbeat")
async def device_heartbeat(
    device_uuid: str,
    request: Request,
    db: Session = Depends(get_db),
    device_auth: dict = Depends(require_device_authentication)
):
    """
    Heartbeat envoyé par l'appareil pour indiquer qu'il est en ligne

    Nécessite authentification JWT.
    """
    # Vérifier que le device_uuid correspond au token
    if device_auth["device_id"] != device_uuid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token ne correspond pas à l'appareil"
        )

    success = DeviceManager.update_device_status(
        db,
        device_uuid,
        DeviceStatus.ONLINE
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appareil non trouvé"
        )

    return {"status": "success", "message": "Heartbeat reçu"}


@router.delete("/{device_id}")
async def delete_device(
    device_id: int,
    db: Session = Depends(get_db)
):
    """
    Supprime un appareil
    """
    success = DeviceManager.delete_device(db, device_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appareil non trouvé"
        )

    return {"status": "success", "message": "Appareil supprimé"}
