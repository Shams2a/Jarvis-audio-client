"""
Modèles pour les groupes audio multi-room
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class AudioGroupType(str, Enum):
    """Types de groupes audio"""
    STEREO = "stereo"        # 2 enceintes (gauche/droite)
    SURROUND = "surround"    # 5.1, 7.1, etc.
    MULTI_ROOM = "multi_room"  # Plusieurs pièces synchronisées
    PARTY = "party"          # Toutes les enceintes de la maison


class AudioGroupCreate(BaseModel):
    """Création d'un groupe audio"""
    name: str = Field(..., description="Nom du groupe (ex: 'Rez-de-chaussée')")
    group_type: AudioGroupType = AudioGroupType.MULTI_ROOM
    device_ids: List[str] = Field(default_factory=list, description="Liste des device_id")
    master_device_id: Optional[str] = None  # Appareil maître pour la synchro
    sync_offset_ms: int = Field(default=0, description="Offset de synchronisation")


class AudioGroupUpdate(BaseModel):
    """Mise à jour d'un groupe audio"""
    name: Optional[str] = None
    device_ids: Optional[List[str]] = None
    master_device_id: Optional[str] = None
    sync_offset_ms: Optional[int] = None
    is_active: Optional[bool] = None


class AudioGroup(BaseModel):
    """Modèle complet d'un groupe audio"""
    id: int
    name: str
    group_type: AudioGroupType
    device_ids: List[str]
    master_device_id: Optional[str]
    sync_offset_ms: int
    is_active: bool = True
    user_id: int
    profile_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AudioGroupResponse(BaseModel):
    """Réponse API pour un groupe audio"""
    status: str = "success"
    data: Optional[AudioGroup] = None
    error: Optional[str] = None


class AudioGroupListResponse(BaseModel):
    """Réponse API pour liste de groupes"""
    status: str = "success"
    data: Optional[List[AudioGroup]] = None
    error: Optional[str] = None


class BroadcastRequest(BaseModel):
    """Requête de broadcast audio vers un groupe"""
    group_id: int
    audio_base64: str
    codec: str = "opus"
    sample_rate: int = 16000
    sync_timestamp: Optional[float] = None  # Timestamp pour synchro précise
