"""
Modèles pour les alertes sur les appareils
"""
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum


class AlertType(str, Enum):
    """Types d'alerte"""
    OFFLINE_TOO_LONG = "offline_too_long"
    ERROR_RATE_HIGH = "error_rate_high"
    LATENCY_HIGH = "latency_high"
    BATTERY_LOW = "battery_low"
    CONNECTION_UNSTABLE = "connection_unstable"


class AlertSeverity(str, Enum):
    """Niveaux de sévérité d'alerte"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class DeviceAlert(BaseModel):
    """Modèle d'alerte d'appareil"""
    id: int
    device_id: str
    alert_type: AlertType
    title: str
    message: str
    severity: AlertSeverity = AlertSeverity.WARNING
    is_resolved: bool = False
    resolved_at: Optional[datetime] = None
    created_at: datetime
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        from_attributes = True


class DeviceAlertCreate(BaseModel):
    """Création d'une alerte"""
    device_id: str
    alert_type: AlertType
    title: str
    message: str
    severity: AlertSeverity = AlertSeverity.WARNING
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DeviceAlertResolve(BaseModel):
    """Résolution d'une alerte"""
    is_resolved: bool = True


class DeviceAlertList(BaseModel):
    """Liste d'alertes"""
    status: str = "success"
    data: list[DeviceAlert]
    total: int
    unresolved_count: int
    page: int = 1
    page_size: int = 50
