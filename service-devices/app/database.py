"""
Configuration de la base de données
"""
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, JSON, Text, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import logging

from .config import settings

logger = logging.getLogger(__name__)

# Engine SQLAlchemy
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Modèles SQLAlchemy
class DeviceDB(Base):
    """Table des appareils"""
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String, unique=True, index=True, nullable=False)
    user_id = Column(Integer, nullable=False)
    profile_id = Column(Integer, nullable=False)
    name = Column(String, nullable=False)
    device_type = Column(String, nullable=False)
    manufacturer = Column(String)
    model = Column(String)
    location = Column(String)
    capabilities = Column(JSON, default=list)
    status = Column(String, default="offline")
    is_paired = Column(Boolean, default=False)
    last_seen = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    device_metadata = Column(JSON, default=dict)


class PairingTokenDB(Base):
    """Table des tokens de pairing"""
    __tablename__ = "pairing_tokens"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String, nullable=False, index=True)
    pin_code = Column(String(10), unique=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class AudioStreamDB(Base):
    """Table des streams audio"""
    __tablename__ = "audio_streams"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, nullable=False)
    stream_type = Column(String, nullable=False)  # 'input' ou 'output'
    status = Column(String, default="starting")
    sample_rate = Column(Integer, default=16000)
    channels = Column(Integer, default=1)
    format = Column(String, default="pcm16")
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime)
    duration_seconds = Column(Integer)
    data_transferred_mb = Column(Float)
    stream_metadata = Column(JSON, default=dict)


class DeviceActivityDB(Base):
    """Table d'historique d'activité des appareils"""
    __tablename__ = "device_activity"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String, nullable=False, index=True)
    activity_type = Column(String, nullable=False)  # 'connection', 'disconnection', 'error', 'pairing', 'status_change'
    description = Column(Text)
    severity = Column(String, default="info")  # 'info', 'warning', 'error', 'critical'
    ip_address = Column(String)
    user_agent = Column(String)
    activity_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class DeviceAlertDB(Base):
    """Table des alertes sur les appareils"""
    __tablename__ = "device_alerts"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String, nullable=False, index=True)
    alert_type = Column(String, nullable=False)  # 'offline_too_long', 'error_rate_high', 'latency_high'
    title = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String, default="warning")  # 'info', 'warning', 'error', 'critical'
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    alert_metadata = Column(JSON, default=dict)


def get_db():
    """Générateur de session DB"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialise les tables"""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("✅ Tables de la base de données créées")
    except Exception as e:
        logger.error(f"❌ Erreur lors de la création des tables: {e}")
