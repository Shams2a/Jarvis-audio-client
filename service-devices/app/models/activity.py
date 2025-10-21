"""
Modèles pour l'historique d'activité des appareils
"""
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum


class ActivityType(str, Enum):
    """Types d'activité"""
    CONNECTION = "connection"
    DISCONNECTION = "disconnection"
    ERROR = "error"
    PAIRING = "pairing"
    STATUS_CHANGE = "status_change"
    HEARTBEAT = "heartbeat"
    WAKE_WORD_DETECTED = "wake_word_detected"


class ActivitySeverity(str, Enum):
    """Niveaux de sévérité"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class DeviceActivity(BaseModel):
    """Modèle d'activité d'appareil"""
    id: int
    device_id: str
    activity_type: ActivityType
    description: Optional[str] = None
    severity: ActivitySeverity = ActivitySeverity.INFO
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    class Config:
        from_attributes = True


class DeviceActivityCreate(BaseModel):
    """Création d'une activité"""
    device_id: str
    activity_type: ActivityType
    description: Optional[str] = None
    severity: ActivitySeverity = ActivitySeverity.INFO
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DeviceActivityList(BaseModel):
    """Liste d'activités"""
    status: str = "success"
    data: list[DeviceActivity]
    total: int
    page: int = 1
    page_size: int = 50
