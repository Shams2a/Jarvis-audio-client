"""
Modèles pour les streams audio
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class StreamStatus(str, Enum):
    """Statuts d'un stream"""
    STARTING = "starting"
    ACTIVE = "active"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


class AudioStreamCreate(BaseModel):
    """Création d'un stream audio"""
    device_id: int
    stream_type: str = Field(..., description="'input' (micro) ou 'output' (enceinte)")
    sample_rate: int = Field(default=16000, description="Hz")
    channels: int = Field(default=1, description="Mono=1, Stereo=2")
    format: str = Field(default="pcm16", description="Format audio")


class AudioStream(BaseModel):
    """Modèle d'un stream audio"""
    id: int
    device_id: int
    stream_type: str
    status: StreamStatus
    sample_rate: int
    channels: int
    format: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    duration_seconds: Optional[int] = None
    data_transferred_mb: Optional[float] = None

    class Config:
        from_attributes = True


class AudioStreamResponse(BaseModel):
    """Réponse API pour un stream"""
    status: str = "success"
    data: Optional[AudioStream] = None
    error: Optional[str] = None
