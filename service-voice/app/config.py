"""
Configuration du service Voice
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Configuration du service"""

    # Service
    SERVICE_NAME: str = "service-voice"
    SERVICE_PORT: int = 8010

    # STT Configuration
    STT_MODEL: str = "base"  # tiny, base, small, medium, large
    STT_LANGUAGE: str = "fr"
    STT_DEVICE: str = "cpu"  # cpu or cuda
    STT_COMPUTE_TYPE: str = "int8"  # int8, float16, float32

    # TTS Configuration
    TTS_MODEL_PATH: str = "/app/models/piper/fr_FR-upmc-medium.onnx"
    TTS_VOICE: str = "fr_FR-upmc-medium"
    TTS_SAMPLE_RATE: int = 22050
    TTS_SPEED: float = 1.0

    # Audio Configuration
    AUDIO_SAMPLE_RATE: int = 16000
    AUDIO_CHUNK_SIZE: int = 4096
    MAX_AUDIO_SIZE_MB: int = 10

    # WebSocket
    WS_HEARTBEAT_INTERVAL: int = 30
    WS_MAX_CONNECTIONS: int = 100

    # Models paths
    WHISPER_MODEL_DIR: str = "/app/models/whisper"
    PIPER_MODEL_DIR: str = "/app/models/piper"

    # JWT Auth (shared with other services)
    JWT_SECRET: str = "change_this_secret_in_production"
    JWT_ALGORITHM: str = "HS256"

    # Redis (for caching)
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 3

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
