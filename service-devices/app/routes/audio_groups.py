"""
Routes pour la gestion des groupes audio multi-room
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..models.audio_group import (
    AudioGroupCreate,
    AudioGroupUpdate,
    AudioGroup,
    AudioGroupResponse,
    AudioGroupListResponse,
    BroadcastRequest
)
from ..services.audio_group_manager import AudioGroupManager
from ..middleware.auth import require_device_authentication

router = APIRouter(prefix="/audio-groups", tags=["audio-groups"])


# Stockage temporaire en mémoire (à remplacer par DB)
_audio_groups_store: dict = {}
_group_id_counter = 1


@router.post("/", response_model=AudioGroupResponse)
async def create_audio_group(
    group_data: AudioGroupCreate,
    request: Request,
    db: Session = Depends(get_db),
    device_auth: dict = Depends(require_device_authentication)
):
    """
    Crée un nouveau groupe audio multi-room

    Permissions: Nécessite authentification JWT

    Example:
    ```json
    {
      "name": "Rez-de-chaussée",
      "group_type": "multi_room",
      "device_ids": ["device-salon", "device-cuisine"],
      "master_device_id": "device-salon"
    }
    ```
    """
    global _group_id_counter

    user_id = device_auth["user_id"]
    profile_id = device_auth["profile_id"]

    group = AudioGroupManager.create_group(
        db=db,
        name=group_data.name,
        group_type=group_data.group_type.value,
        device_ids=group_data.device_ids,
        user_id=user_id,
        profile_id=profile_id,
        master_device_id=group_data.master_device_id
    )

    if not group:
        return AudioGroupResponse(
            status="error",
            error="Impossible de créer le groupe audio"
        )

    # Stocker temporairement (à remplacer par DB)
    group_id = _group_id_counter
    _group_id_counter += 1
    group["id"] = group_id
    _audio_groups_store[group_id] = group

    return AudioGroupResponse(
        status="success",
        data=AudioGroup(**group)
    )


@router.get("/", response_model=AudioGroupListResponse)
async def list_audio_groups(
    request: Request,
    db: Session = Depends(get_db),
    device_auth: dict = Depends(require_device_authentication)
):
    """
    Liste tous les groupes audio de l'utilisateur
    """
    user_id = device_auth["user_id"]
    profile_id = device_auth["profile_id"]

    # Filtrer par user_id et profile_id
    user_groups = [
        AudioGroup(**group)
        for group in _audio_groups_store.values()
        if group["user_id"] == user_id and group["profile_id"] == profile_id
    ]

    return AudioGroupListResponse(
        status="success",
        data=user_groups
    )


@router.get("/{group_id}", response_model=AudioGroupResponse)
async def get_audio_group(
    group_id: int,
    request: Request,
    device_auth: dict = Depends(require_device_authentication)
):
    """
    Récupère les détails d'un groupe audio
    """
    group = _audio_groups_store.get(group_id)

    if not group:
        return AudioGroupResponse(
            status="error",
            error="Groupe non trouvé"
        )

    # Vérifier les permissions
    if group["user_id"] != device_auth["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès refusé"
        )

    return AudioGroupResponse(
        status="success",
        data=AudioGroup(**group)
    )


@router.post("/{group_id}/broadcast")
async def broadcast_to_group(
    group_id: int,
    broadcast: BroadcastRequest,
    request: Request,
    device_auth: dict = Depends(require_device_authentication)
):
    """
    Broadcast audio vers tous les appareils d'un groupe

    Utilisé par le service-voice pour envoyer du TTS synchronisé.

    Example:
    ```json
    {
      "group_id": 1,
      "audio_base64": "...",
      "codec": "opus",
      "sample_rate": 16000,
      "sync_timestamp": 1234567890.123
    }
    ```

    Flow:
    1. Service-voice génère audio TTS
    2. Envoie via cet endpoint vers un groupe
    3. Tous les appareils du groupe reçoivent l'audio
    4. Lecture synchronisée au timestamp spécifié
    """
    group = _audio_groups_store.get(group_id)

    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Groupe non trouvé"
        )

    # Vérifier permissions
    if group["user_id"] != device_auth["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès refusé"
        )

    # Décoder audio
    import base64
    audio_data = base64.b64decode(broadcast.audio_base64)

    # Broadcast
    success = await AudioGroupManager.broadcast_audio(
        group=group,
        audio_data=audio_data,
        codec=broadcast.codec,
        sample_rate=broadcast.sample_rate,
        sync_timestamp=broadcast.sync_timestamp
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur lors du broadcast"
        )

    return {
        "status": "success",
        "message": f"Audio broadcasté vers {len(group['device_ids'])} appareils"
    }


@router.delete("/{group_id}")
async def delete_audio_group(
    group_id: int,
    request: Request,
    device_auth: dict = Depends(require_device_authentication)
):
    """
    Supprime un groupe audio
    """
    group = _audio_groups_store.get(group_id)

    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Groupe non trouvé"
        )

    # Vérifier permissions
    if group["user_id"] != device_auth["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès refusé"
        )

    del _audio_groups_store[group_id]

    return {"status": "success", "message": "Groupe supprimé"}


@router.get("/{group_id}/stats")
async def get_group_stats(
    group_id: int,
    request: Request,
    device_auth: dict = Depends(require_device_authentication)
):
    """
    Retourne les statistiques d'un groupe (appareils online, etc.)
    """
    group = _audio_groups_store.get(group_id)

    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Groupe non trouvé"
        )

    # Vérifier permissions
    if group["user_id"] != device_auth["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès refusé"
        )

    stats = AudioGroupManager.get_group_stats(group)

    return {
        "status": "success",
        "data": stats
    }
