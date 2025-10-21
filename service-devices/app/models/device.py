"""
Modèles de données pour les appareils
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class DeviceType(str, Enum):
    """Types d'appareils supportés"""
    MICROPHONE = "microphone"
    SPEAKER = "speaker"
    COMBO = "combo"  # Micro + Enceinte


class DeviceStatus(str, Enum):
    """Statuts d'un appareil"""
    OFFLINE = "offline"
    ONLINE = "online"
    ACTIVE = "active"  # En cours d'utilisation
    ERROR = "error"


class DeviceCapability(str, Enum):
    """Capacités d'un appareil"""
    AUDIO_INPUT = "audio_input"    # Microphone
    AUDIO_OUTPUT = "audio_output"  # Enceinte
    WAKE_WORD = "wake_word"        # Détection mot d'éveil
    NOISE_CANCEL = "noise_cancel"  # Réduction de bruit


class DeviceBase(BaseModel):
    """Base pour les appareils"""
    name: str = Field(..., description="Nom de l'appareil (ex: 'Micro Salon')")
    device_type: DeviceType
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    location: Optional[str] = None  # Ex: "Salon", "Cuisine"
    capabilities: List[DeviceCapability] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DeviceCreate(DeviceBase):
    """Modèle pour la création d'un appareil"""
    device_id: str = Field(..., description="UUID unique généré par l'appareil")


class DeviceUpdate(BaseModel):
    """Modèle pour la mise à jour d'un appareil"""
    name: Optional[str] = None
    location: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class Device(DeviceBase):
    """Modèle complet d'un appareil"""
    id: int
    device_id: str
    user_id: int
    profile_id: int
    status: DeviceStatus = DeviceStatus.OFFLINE
    is_paired: bool = False
    last_seen: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DeviceResponse(BaseModel):
    """Réponse API pour un appareil"""
    status: str = "success"
    data: Optional[Device] = None
    error: Optional[str] = None


class DeviceListResponse(BaseModel):
    """Réponse API pour liste d'appareils"""
    status: str = "success"
    data: Optional[List[Device]] = None
    error: Optional[str] = None
