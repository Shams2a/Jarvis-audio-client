"""
Routes REST pour STT et TTS
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import Response
import base64

from ..models import (
    StandardResponse,
    STTRequest,
    STTResponse,
    TTSRequest,
    TTSResponse,
    HealthResponse,
    VoiceStats
)
# STT temporairement désactivé (problème PyAV/faster-whisper)
# from ..utils.stt_engine import stt_engine
from ..utils.tts_engine import tts_engine
from ..utils.jarvis_voice_manager import jarvis_voice, JarvisEmotion, JarvisTone
from ..logger import logger
from ..config import settings

router = APIRouter(prefix="/voice", tags=["Voice"])


# ==========================================
# Health & Status
# ==========================================

@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check du service vocal

    Returns:
        Status du service, modèles chargés, disponibilité
    """
    return HealthResponse(
        status="healthy",
        service=settings.SERVICE_NAME,
        version="1.0.0",
        stt_available=False,  # STT désactivé temporairement
        tts_available=tts_engine.is_loaded(),
        models_loaded={
            "stt_model": None,  # STT désactivé temporairement
            "tts_voice": settings.TTS_VOICE if tts_engine.is_loaded() else None
        }
    )


# ==========================================
# STT (Speech-to-Text) - TEMPORAIREMENT DÉSACTIVÉ
# ==========================================

# STT endpoints désactivés (problème PyAV/faster-whisper)
# @router.post("/stt/transcribe", response_model=StandardResponse[STTResponse])
# async def transcribe_audio(...):
#     ...
#
# @router.post("/stt/transcribe-base64", response_model=StandardResponse[STTResponse])
# async def transcribe_audio_base64(...):
#     ...


# ==========================================
# TTS (Text-to-Speech)
# ==========================================

@router.post("/tts/synthesize", response_model=StandardResponse[TTSResponse])
async def synthesize_speech(request: TTSRequest):
    """
    Synthétise du texte en audio

    Args:
        request: Requête TTS avec texte, voix, vitesse

    Returns:
        Audio encodé en base64 + métadonnées

    Example:
        ```bash
        curl -X POST "http://localhost:8010/voice/tts/synthesize" \\
          -H "Content-Type: application/json" \\
          -d '{"text": "Bonjour, comment allez-vous ?", "speed": 1.0}'
        ```
    """
    try:
        logger.info(
            f"TTS synthèse demandée",
            text_length=len(request.text),
            voice=request.voice or settings.TTS_VOICE,
            speed=request.speed
        )

        # Validation
        if len(request.text) == 0:
            return StandardResponse.failure("Texte vide")

        # Synthèse avec la voix unique de Jarvis
        # NOTE: On utilise jarvis_voice au lieu de tts_engine directement
        # pour garantir la cohérence de la voix
        result = await jarvis_voice.speak(
            text=request.text,
            speed_override=request.speed if request.speed != 1.0 else None,
            output_format=request.format
        )

        # Construire réponse
        response_data = TTSResponse(
            audio_base64=result["audio_base64"],
            duration_seconds=result["duration_seconds"],
            sample_rate=result["sample_rate"],
            format=result["format"],
            processing_time_ms=result["processing_time_ms"]
        )

        return StandardResponse.success(response_data)

    except Exception as e:
        logger.error(f"Erreur synthèse TTS: {str(e)}")
        return StandardResponse.failure(f"Erreur: {str(e)}")


@router.post("/tts/synthesize-audio")
async def synthesize_speech_audio(request: TTSRequest):
    """
    Synthétise du texte en audio (retour binaire direct)

    Retourne directement l'audio au lieu de base64
    Pratique pour jouer directement dans un <audio> tag

    Returns:
        Audio binaire (application/octet-stream)

    Example:
        ```html
        <audio controls>
          <source src="/voice/tts/synthesize-audio?text=Bonjour" type="audio/wav">
        </audio>
        ```
    """
    try:
        # Utiliser la voix unique de Jarvis
        result = await jarvis_voice.speak(
            text=request.text,
            speed_override=request.speed if request.speed != 1.0 else None,
            output_format=request.format
        )

        # Retourner audio binaire
        return Response(
            content=result["audio_data"],
            media_type="audio/wav",
            headers={
                "Content-Disposition": f'inline; filename="speech.{request.format}"'
            }
        )

    except Exception as e:
        logger.error(f"Erreur synthèse audio: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================
# Jarvis Voice Info & Testing
# ==========================================

@router.get("/jarvis/voice-info")
async def get_jarvis_voice_info():
    """
    Retourne les informations sur la voix de Jarvis

    Returns:
        Configuration vocale de Jarvis

    Example:
        ```bash
        curl http://localhost:8010/voice/jarvis/voice-info
        ```
    """
    try:
        voice_info = jarvis_voice.get_voice_info()

        return StandardResponse.success(voice_info)

    except Exception as e:
        logger.error(f"Erreur récupération voice info: {e}")
        return StandardResponse.failure(str(e))


@router.post("/jarvis/test-emotions")
async def test_jarvis_emotions(text: str = "Bonjour, je suis Jarvis"):
    """
    Teste toutes les émotions de Jarvis

    Génère un échantillon audio pour chaque émotion disponible

    Args:
        text: Texte à synthétiser (optionnel)

    Returns:
        Dictionnaire {emotion: audio_base64} pour chaque émotion

    Example:
        ```bash
        curl -X POST "http://localhost:8010/voice/jarvis/test-emotions?text=Bonjour"
        ```
    """
    try:
        results = {}

        for emotion in JarvisEmotion:
            result = await jarvis_voice.speak(
                text=text,
                emotion=emotion
            )

            results[emotion.value] = {
                "audio_base64": result["audio_base64"],
                "duration_seconds": result["duration_seconds"],
                "processing_time_ms": result["processing_time_ms"]
            }

        return StandardResponse.success({
            "test_text": text,
            "emotions_tested": len(results),
            "results": results
        })

    except Exception as e:
        logger.error(f"Erreur test émotions: {e}")
        return StandardResponse.failure(str(e))


# ==========================================
# Stats & Monitoring
# ==========================================

# Variables globales pour stats (en production: utiliser Redis)
_stats = {
    "stt_requests": 0,
    "tts_requests": 0,
    "total_audio_minutes": 0.0,
    "stt_processing_times": [],
    "tts_processing_times": []
}


@router.get("/stats", response_model=VoiceStats)
async def get_stats():
    """
    Statistiques d'utilisation du service

    Returns:
        Statistiques STT/TTS, temps de traitement, connexions actives
    """
    avg_stt_time = sum(_stats["stt_processing_times"]) / len(_stats["stt_processing_times"]) if _stats["stt_processing_times"] else 0
    avg_tts_time = sum(_stats["tts_processing_times"]) / len(_stats["tts_processing_times"]) if _stats["tts_processing_times"] else 0

    return VoiceStats(
        total_stt_requests=_stats["stt_requests"],
        total_tts_requests=_stats["tts_requests"],
        total_audio_minutes_processed=_stats["total_audio_minutes"],
        average_stt_processing_time_ms=avg_stt_time,
        average_tts_processing_time_ms=avg_tts_time,
        active_websocket_connections=0  # À implémenter
    )
