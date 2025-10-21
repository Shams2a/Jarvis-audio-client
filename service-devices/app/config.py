"""
Configuration du service Devices
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Configuration de l'application"""

    # Service info
    service_name: str = "service-devices"
    service_port: int = 8000

    # Database
    database_url: str = "postgresql://jarvis:jarvis123@postgres:5432/jarvis"

    # JWT
    jwt_secret: str = "your-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiration: int = 86400  # 24 heures

    # Pairing
    pairing_pin_length: int = 6
    pairing_expiration: int = 300  # 5 minutes

    # Audio streaming
    default_sample_rate: int = 16000
    default_channels: int = 1
    max_stream_duration: int = 3600  # 1 heure max par stream

    # Service Voice
    service_voice_url: str = "http://service-voice:8000"

    # Service Registry
    service_registry_url: str = "http://service-gateway:8000/registry"

    # RabbitMQ
    rabbitmq_url: str = "amqp://jarvis:jarvis_secret@rabbitmq:5672/"

    # Monitoring & Alerts
    offline_alert_threshold_minutes: int = 30
    activity_retention_days: int = 90

    # CORS
    cors_origins: list = ["http://localhost:3000", "http://localhost:8080"]

    class Config:
        env_file = ".env"


settings = Settings()
