"""
Moteur STT (Speech-to-Text) avec Faster-Whisper
"""
import time
import tempfile
import os
from typing import Optional, List, Dict, Any
from faster_whisper import WhisperModel
import numpy as np
import soundfile as sf

from ..config import settings
from ..logger import logger


class STTEngine:
    """
    Moteur de transcription audio → texte

    Utilise Faster-Whisper pour performance optimale:
    - 4x plus rapide que Whisper OpenAI
    - Moins de mémoire
    - Support GPU/CPU
    """

    def __init__(self):
        self.model = None
        self.model_name = settings.STT_MODEL
        self.language = settings.STT_LANGUAGE
        self.device = settings.STT_DEVICE
        self.compute_type = settings.STT_COMPUTE_TYPE

    def load_model(self):
        """
        Charge le modèle Whisper

        Modèles disponibles:
        - tiny: 39M params, ~1GB RAM, rapide
        - base: 74M params, ~1GB RAM, bon compromis
        - small: 244M params, ~2GB RAM, qualité++
        - medium: 769M params, ~5GB RAM, très bonne qualité
        - large: 1550M params, ~10GB RAM, meilleure qualité
        """
        try:
            logger.info(
                f"Chargement modèle Whisper: {self.model_name}",
                device=self.device,
                compute_type=self.compute_type
            )

            self.model = WhisperModel(
                self.model_name,
                device=self.device,
                compute_type=self.compute_type,
                download_root=settings.WHISPER_MODEL_DIR
            )

            logger.info("✅ Modèle Whisper chargé avec succès")
            return True

        except Exception as e:
            logger.error(f"Erreur chargement modèle Whisper: {str(e)}")
            return False

    async def transcribe(
        self,
        audio_data: bytes,
        language: Optional[str] = None,
        with_timestamps: bool = False
    ) -> Dict[str, Any]:
        """
        Transcrit un fichier audio en texte

        Args:
            audio_data: Données audio (WAV, MP3, OGG, etc.)
            language: Code langue (fr, en, es, etc.) - auto-detect si None
            with_timestamps: Retourner segments avec timestamps

        Returns:
            {
                "text": "transcription complète",
                "language": "fr",
                "confidence": 0.95,
                "segments": [...] si with_timestamps=True,
                "processing_time_ms": 250
            }
        """
        start_time = time.time()

        if self.model is None:
            self.load_model()

        try:
            # Sauvegarder l'audio dans un fichier temporaire
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_file:
                tmp_file.write(audio_data)
                tmp_audio_path = tmp_file.name

            # Langue par défaut
            lang = language or self.language

            # Transcription
            segments, info = self.model.transcribe(
                tmp_audio_path,
                language=lang,
                beam_size=5,
                vad_filter=True,  # Voice Activity Detection
                word_timestamps=with_timestamps
            )

            # Collecter les segments
            full_text = ""
            segments_list = []
            total_confidence = 0
            segment_count = 0

            for segment in segments:
                full_text += segment.text + " "

                if with_timestamps:
                    segments_list.append({
                        "start": segment.start,
                        "end": segment.end,
                        "text": segment.text.strip(),
                        "confidence": getattr(segment, 'confidence', None)
                    })

                # Moyenne de confiance
                if hasattr(segment, 'confidence') and segment.confidence:
                    total_confidence += segment.confidence
                    segment_count += 1

            full_text = full_text.strip()

            # Calculer confiance moyenne
            avg_confidence = total_confidence / segment_count if segment_count > 0 else None

            # Temps de traitement
            processing_time = (time.time() - start_time) * 1000

            # Nettoyer fichier temporaire
            os.unlink(tmp_audio_path)

            logger.info(
                f"✅ Transcription réussie: {len(full_text)} caractères",
                language=info.language,
                duration=f"{info.duration:.2f}s",
                processing_time_ms=f"{processing_time:.0f}ms"
            )

            result = {
                "text": full_text,
                "language": info.language,
                "confidence": avg_confidence,
                "processing_time_ms": processing_time,
                "audio_duration_seconds": info.duration
            }

            if with_timestamps:
                result["segments"] = segments_list

            return result

        except Exception as e:
            logger.error(f"Erreur transcription: {str(e)}")
            raise

    async def transcribe_stream(
        self,
        audio_chunks: List[bytes],
        language: Optional[str] = None
    ):
        """
        Transcription en streaming (pour WebSocket)

        Traite des chunks audio au fur et à mesure
        """
        # Combiner les chunks en un seul buffer
        full_audio = b''.join(audio_chunks)

        # Transcription complète
        result = await self.transcribe(full_audio, language, with_timestamps=False)

        return result

    def is_loaded(self) -> bool:
        """Vérifie si le modèle est chargé"""
        return self.model is not None

    def unload_model(self):
        """Décharge le modèle de la mémoire"""
        if self.model:
            del self.model
            self.model = None
            logger.info("Modèle Whisper déchargé")


# Instance globale
stt_engine = STTEngine()
