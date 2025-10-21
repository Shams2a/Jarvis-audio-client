"""
Service Voice - STT + TTS pour Jarvis
Point d'entrée principal
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from .config import settings
from .logger import logger
from .routers import voice, websocket_voice, voice_auth, broadcast
# STT temporairement désactivé (problème PyAV/faster-whisper)
# from .utils.stt_engine import stt_engine
from .utils.tts_engine import tts_engine
from .utils.voice_recognition_engine import voice_recognition_engine
from .utils.jarvis_voice_manager import jarvis_voice


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gestionnaire du cycle de vie de l'application

    Startup:
    - Charge les modèles STT/TTS
    - Initialise les connexions

    Shutdown:
    - Décharge les modèles
    - Ferme les connexions
    """
    # ==================== STARTUP ====================
    logger.info(f"🚀 Démarrage {settings.SERVICE_NAME}...")

    # Charger modèles STT et TTS
    logger.info("📥 Chargement des modèles...")

    try:
        # STT (Whisper) - TEMPORAIREMENT DÉSACTIVÉ
        logger.warning("⚠️ STT désactivé temporairement (problème PyAV/faster-whisper)")
        # stt_loaded = stt_engine.load_model()
        # if stt_loaded:
        #     logger.info("✅ Modèle STT (Whisper) chargé")
        # else:
        #     logger.warning("⚠️ Modèle STT non chargé (sera chargé à la première requête)")

        # TTS (Piper)
        tts_loaded = tts_engine.load_model()
        if tts_loaded:
            logger.info("✅ Modèle TTS (Piper) chargé")
        else:
            logger.warning("⚠️ Modèle TTS non chargé (sera chargé à la première requête)")

        # Voice Recognition (Resemblyzer)
        voice_recognition_loaded = voice_recognition_engine.load_model()
        if voice_recognition_loaded:
            logger.info("✅ Modèle Voice Recognition (Resemblyzer) chargé")
        else:
            logger.warning("⚠️ Modèle Voice Recognition non chargé (sera chargé à la première requête)")

        # Validation de la voix de Jarvis
        logger.info("\n🎙️ Validation de la voix de Jarvis...")
        jarvis_voice_valid = jarvis_voice.validate_consistency()
        if jarvis_voice_valid:
            logger.info("✅ Voix de Jarvis validée et prête")
        else:
            logger.warning("⚠️ Problème de configuration de la voix de Jarvis")

    except Exception as e:
        logger.error(f"❌ Erreur chargement modèles: {str(e)}")

    logger.info(f"✅ {settings.SERVICE_NAME} démarré sur le port {settings.SERVICE_PORT}")

    yield

    # ==================== SHUTDOWN ====================
    logger.info(f"🛑 Arrêt {settings.SERVICE_NAME}...")

    # Décharger modèles
    # stt_engine.unload_model()  # STT désactivé temporairement
    tts_engine.unload_model()
    voice_recognition_engine.unload_model()

    logger.info("✅ Service arrêté proprement")


# ==================== APPLICATION ====================

app = FastAPI(
    title="Jarvis Voice Service",
    description="""
    🎙️ Service vocal unifié pour Jarvis (STT + TTS)

    ## Fonctionnalités

    ### 🎤 STT (Speech-to-Text)
    - Transcription audio → texte
    - Support multi-langues (français optimisé)
    - Streaming temps réel via WebSocket
    - Timestamps et segmentation

    ### 🔊 TTS (Text-to-Speech)
    - Synthèse texte → audio naturel
    - Voix françaises de qualité
    - Contrôle vitesse et ton
    - Streaming temps réel

    ### 🔌 Intégrations
    - API REST pour intégrations simples
    - WebSocket pour streaming bidirectionnel
    - Support Raspberry Pi satellites
    - Frontend web compatible

    ## Technologies

    - **STT**: Faster-Whisper (4x plus rapide que Whisper OpenAI)
    - **TTS**: Piper (VITS neural, temps réel)
    - **Framework**: FastAPI + WebSocket
    - **Langues**: Français (fr), Anglais (en), etc.
    """,
    version="1.0.0",
    lifespan=lifespan
)

# ==================== CORS ====================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # Frontend
        "http://localhost:5173",  # Vite dev server
        "http://localhost:8004",  # Service decision
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== ROUTES ====================

# Include routers
app.include_router(voice.router)
app.include_router(websocket_voice.router)
app.include_router(voice_auth.router)  # Voice Authentication
app.include_router(broadcast.router)  # Voice Broadcast


# ==================== ROOT ====================

@app.get("/capabilities")
async def get_capabilities():
    """
    Endpoint pour exposer les capabilities du service au Service Registry

    Retourne les capabilities auto-descriptives du service
    """
    return {
        "service_name": "service-voice",
        "description": "Service vocal unifié (STT + TTS) pour JARVIS",
        "version": "1.0.0",
        "intentions": [],  # service-voice ne gère pas d'intentions utilisateur directes
        "features": {
            "stt": {
                "description": "Reconnaissance vocale (Speech-to-Text)",
                "endpoint": "/voice/stt/transcribe",
                "model": settings.STT_MODEL,
                "language": settings.STT_LANGUAGE,
                "device": settings.STT_DEVICE,
                "engine": "Faster-Whisper",
                "supports_streaming": True,
                "supports_timestamps": True
            },
            "tts": {
                "description": "Synthèse vocale (Text-to-Speech)",
                "endpoint": "/voice/tts/synthesize",
                "voice": settings.TTS_VOICE,
                "engine": "Piper",
                "sample_rate": settings.TTS_SAMPLE_RATE,
                "supports_streaming": True,
                "realtime": True
            },
            "websocket": {
                "description": "Streaming bidirectionnel temps réel",
                "endpoint": "/ws/voice",
                "features": ["stt_streaming", "tts_streaming"]
            },
            "languages": {
                "description": "Langues supportées",
                "stt_languages": ["fr", "en"],
                "tts_languages": ["fr-FR", "en-US"]
            }
        }
    }


@app.get("/")
async def root():
    """
    Point d'entrée du service

    Returns:
        Informations du service
    """
    return {
        "service": settings.SERVICE_NAME,
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "health": "/voice/health",
            "capabilities": "/capabilities",
            "docs": "/docs",
            "stt": "/voice/stt/transcribe",
            "tts": "/voice/tts/synthesize",
            "websocket": "/ws/voice"
        },
        "models": {
            "stt": {
                "name": settings.STT_MODEL,
                "language": settings.STT_LANGUAGE,
                "device": settings.STT_DEVICE,
                "loaded": False,  # STT désactivé temporairement
                "status": "disabled (PyAV dependency issue)"
            },
            "tts": {
                "voice": settings.TTS_VOICE,
                "sample_rate": settings.TTS_SAMPLE_RATE,
                "loaded": tts_engine.is_loaded()
            }
        }
    }


@app.get("/health")
async def health():
    """
    Health check endpoint pour Docker healthcheck

    Returns:
        Statut de santé du service avec détails des modèles
    """
    return {
        "status": "healthy",
        "service": "service-voice",
        "version": "1.0.0",
        "models": {
            "stt": {
                "loaded": False,  # STT désactivé temporairement
                "model": settings.STT_MODEL,
                "status": "disabled"
            },
            "tts": {
                "loaded": tts_engine.is_loaded(),
                "voice": settings.TTS_VOICE
            }
        }
    }


@app.get("/ping")
async def ping():
    """Simple ping endpoint"""
    return {"status": "pong"}


# ==================== ERROR HANDLERS ====================

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Gestionnaire d'erreurs global"""
    logger.error(f"Erreur non gérée: {str(exc)}", exc_info=exc)

    return {
        "status": "error",
        "error": str(exc)
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.SERVICE_PORT,
        reload=True,
        log_level="info"
    )
