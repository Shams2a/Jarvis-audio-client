"""
Modèles Pydantic pour le service Voice
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Generic, TypeVar, Literal
from datetime import datetime


# ==========================================
# Modèles de réponse standard
# ==========================================

T = TypeVar('T')


class StandardResponse(BaseModel, Generic[T]):
    """Réponse standard de l'API"""
    status: Literal["success", "error"]
    data: Optional[T] = None
    error: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @classmethod
    def success(cls, data: T):
        return cls(status="success", data=data)

    @classmethod
    def failure(cls, error: str):
        return cls(status="error", error=error)


# ==========================================
# STT Models
# ==========================================

class STTRequest(BaseModel):
    """Requête de transcription STT"""
    language: Optional[str] = "fr"
    model: Optional[str] = None  # Override default model


class STTResponse(BaseModel):
    """Réponse de transcription"""
    text: str
    language: str
    confidence: Optional[float] = None
    processing_time_ms: float
    segments: Optional[List[dict]] = None  # Segments détaillés avec timestamps


class STTStreamChunk(BaseModel):
    """Chunk de transcription en streaming"""
    text: str
    is_final: bool
    confidence: Optional[float] = None
    timestamp_start: Optional[float] = None
    timestamp_end: Optional[float] = None


# ==========================================
# TTS Models
# ==========================================

class TTSRequest(BaseModel):
    """Requête de synthèse vocale"""
    text: str = Field(..., min_length=1, max_length=5000)
    voice: Optional[str] = None  # Override default voice
    speed: Optional[float] = Field(default=1.0, ge=0.5, le=2.0)
    format: Literal["wav", "mp3", "ogg"] = "wav"


class TTSResponse(BaseModel):
    """Réponse de synthèse vocale"""
    audio_base64: Optional[str] = None  # Audio encodé en base64
    audio_url: Optional[str] = None  # URL temporaire si trop gros
    duration_seconds: float
    sample_rate: int
    format: str
    processing_time_ms: float


# ==========================================
# WebSocket Models
# ==========================================

class WSMessage(BaseModel):
    """Message WebSocket générique"""
    type: Literal["stt", "tts", "ping", "pong", "error"]
    data: Optional[dict] = None
    error: Optional[str] = None


class WSSTTMessage(BaseModel):
    """Message WebSocket STT"""
    type: Literal["audio_chunk", "audio_end"]
    audio_data: Optional[str] = None  # Base64 encoded audio chunk
    language: Optional[str] = "fr"


class WSTTSMessage(BaseModel):
    """Message WebSocket TTS"""
    type: Literal["text"]
    text: str
    voice: Optional[str] = None
    speed: Optional[float] = 1.0


# ==========================================
# Health & Stats Models
# ==========================================

class HealthResponse(BaseModel):
    """Réponse health check"""
    status: str
    service: str
    version: str
    stt_available: bool
    tts_available: bool
    models_loaded: dict


class VoiceStats(BaseModel):
    """Statistiques du service"""
    total_stt_requests: int
    total_tts_requests: int
    total_audio_minutes_processed: float
    average_stt_processing_time_ms: float
    average_tts_processing_time_ms: float
    active_websocket_connections: int


# ==========================================
# Voice Authentication Models
# ==========================================

class VoiceEnrollmentStartRequest(BaseModel):
    """Requête pour démarrer un enrollment vocal"""
    user_id: int = Field(..., gt=0)
    profile_id: int = Field(..., gt=0)
    required_samples: int = Field(default=5, ge=3, le=10)


class VoiceEnrollmentStartResponse(BaseModel):
    """Réponse de démarrage d'enrollment"""
    enrollment_id: str  # UUID
    user_id: int
    profile_id: int
    required_samples: int
    current_sample: int
    instructions: List[str]
    enrollment_phrases: List[str]
    expires_at: datetime


class VoiceEnrollmentSampleRequest(BaseModel):
    """Requête pour soumettre un échantillon audio"""
    enrollment_id: str
    sample_number: int = Field(..., ge=1)
    audio_base64: str = Field(..., min_length=1)


class VoiceEnrollmentSampleResponse(BaseModel):
    """Réponse après soumission d'échantillon"""
    enrollment_id: str
    sample_number: int
    total_samples: int
    quality_score: float
    is_acceptable: bool
    issues: List[str]
    next_phrase: Optional[str] = None
    is_complete: bool


class VoiceEnrollmentCompleteRequest(BaseModel):
    """Requête pour finaliser l'enrollment"""
    enrollment_id: str


class VoiceEnrollmentCompleteResponse(BaseModel):
    """Réponse de finalisation d'enrollment"""
    voice_profile_id: int
    user_id: int
    profile_id: int
    enrollment_quality_score: float
    sample_count: int
    total_duration_seconds: float
    confidence_threshold: float
    message: str


class VoiceAuthenticateRequest(BaseModel):
    """Requête d'authentification vocale"""
    audio_base64: str = Field(..., min_length=1)
    min_confidence: Optional[float] = Field(default=0.75, ge=0.5, le=1.0)


class VoiceMatchInfo(BaseModel):
    """Information sur un match utilisateur"""
    user_id: int
    confidence: float
    username: Optional[str] = None


class VoiceAuthenticateResponse(BaseModel):
    """Réponse d'authentification vocale"""
    authenticated: bool
    user_id: Optional[int] = None
    profile_id: Optional[int] = None
    username: Optional[str] = None
    confidence: float
    threshold: float
    top_matches: List[VoiceMatchInfo]
    message: str


class VoiceProfileResponse(BaseModel):
    """Profil vocal d'un utilisateur"""
    voice_profile_id: int
    user_id: int
    profile_id: int
    is_active: bool
    is_verified: bool
    confidence_threshold: float
    enrollment_quality_score: Optional[float] = None
    sample_count: int
    total_authentications: int
    successful_authentications: int
    failed_authentications: int
    success_rate_percent: float
    average_auth_confidence: Optional[float] = None
    last_authentication_at: Optional[datetime] = None
    created_at: datetime


class VoiceProfileStatsResponse(BaseModel):
    """Statistiques globales des profils vocaux"""
    total_profiles: int
    active_profiles: int
    verified_profiles: int
    total_authentications: int
    successful_authentications: int
    global_success_rate: float


# ==========================================
# Broadcast Models
# ==========================================

class BroadcastSpeakRequest(BaseModel):
    """Requête pour diffuser un message vocal"""
    text: str = Field(..., min_length=1, max_length=5000, description="Texte à synthétiser et diffuser")
    user_id: int = Field(..., gt=0, description="ID utilisateur cible")
    profile_id: int = Field(..., gt=0, description="ID profil cible")
    importance: Literal["low", "normal", "high", "urgent"] = Field(default="normal", description="Niveau d'importance du message")
    speed: Optional[float] = Field(default=1.0, ge=0.5, le=2.0, description="Vitesse de parole")
    targets: Optional[List[str]] = Field(default=None, description="Cibles spécifiques: ['frontend', 'devices', 'all']")


class BroadcastSpeakResponse(BaseModel):
    """Réponse de broadcast vocal"""
    broadcast_id: str
    text: str
    audio_base64: str
    duration_seconds: float
    targets_sent: List[str]
    processing_time_ms: float
