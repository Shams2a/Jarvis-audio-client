"""
Moteur TTS (Text-to-Speech) avec Piper
"""
import time
import base64
import io
from typing import Optional, Literal
import numpy as np
import wave

# Note: piper-tts nécessite installation spécifique
# Alternative: on utilise une implémentation simple pour le moment
from ..config import settings
from ..logger import logger


class TTSEngine:
    """
    Moteur de synthèse vocale texte → audio

    Utilise Piper TTS (rapide, local, qualité excellente):
    - Modèles VITS neuronaux
    - Support multi-langues
    - Temps réel
    - Contrôle vitesse, ton
    """

    def __init__(self):
        self.model = None
        self.voice = settings.TTS_VOICE
        self.sample_rate = settings.TTS_SAMPLE_RATE
        self.speed = settings.TTS_SPEED
        self.model_path = settings.TTS_MODEL_PATH

    def load_model(self):
        """
        Charge le modèle TTS

        Modèles Piper français disponibles:
        - fr_FR-upmc-medium: Voix française naturelle (recommandé)
        - fr_FR-siwis-medium: Alternative
        - fr_FR-tom-medium: Voix masculine
        """
        try:
            logger.info(f"Chargement modèle TTS Piper: {self.voice}")

            # Import conditionnel (Piper peut ne pas être installé)
            try:
                from piper import PiperVoice

                self.model = PiperVoice.load(
                    self.model_path,
                    use_cuda=settings.STT_DEVICE == "cuda"
                )

                logger.info("✅ Modèle Piper TTS chargé avec succès")
                return True

            except ImportError:
                logger.warning(
                    "⚠️ Piper TTS non disponible, utilisation fallback simple"
                )
                self.model = "simple"  # Fallback to simple TTS
                return True

        except Exception as e:
            logger.error(f"Erreur chargement modèle TTS: {str(e)}")
            return False

    async def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: Optional[float] = None,
        output_format: Literal["wav", "mp3", "ogg"] = "wav"
    ) -> dict:
        """
        Synthétise du texte en audio

        Args:
            text: Texte à synthétiser
            voice: Voix à utiliser (override config)
            speed: Vitesse de parole (0.5-2.0)
            output_format: Format audio de sortie

        Returns:
            {
                "audio_data": bytes,
                "audio_base64": str (base64 encoded),
                "duration_seconds": float,
                "sample_rate": int,
                "processing_time_ms": float
            }
        """
        start_time = time.time()

        if self.model is None:
            self.load_model()

        try:
            # Paramètres
            actual_speed = speed or self.speed
            actual_voice = voice or self.voice

            # Synthèse audio
            if self.model == "simple":
                # Fallback: TTS simple (pour développement/test)
                audio_data = await self._simple_tts(text, actual_speed)
            else:
                # Piper TTS
                audio_data = await self._piper_tts(text, actual_speed)

            # Calculer durée
            duration_seconds = len(audio_data) / (self.sample_rate * 2)  # 16-bit audio

            # Encoder en base64 pour transmission
            audio_base64 = base64.b64encode(audio_data).decode('utf-8')

            # Temps de traitement
            processing_time = (time.time() - start_time) * 1000

            logger.info(
                f"✅ Synthèse TTS réussie: {len(text)} caractères",
                duration_seconds=f"{duration_seconds:.2f}s",
                processing_time_ms=f"{processing_time:.0f}ms",
                speed=actual_speed
            )

            return {
                "audio_data": audio_data,
                "audio_base64": audio_base64,
                "duration_seconds": duration_seconds,
                "sample_rate": self.sample_rate,
                "format": output_format,
                "processing_time_ms": processing_time
            }

        except Exception as e:
            logger.error(f"Erreur synthèse TTS: {str(e)}")
            raise

    async def _piper_tts(self, text: str, speed: float) -> bytes:
        """
        Synthèse avec Piper TTS
        """
        # Générer audio avec Piper
        audio_stream = io.BytesIO()

        # Piper génère des chunks de numpy arrays
        for audio_chunk in self.model.synthesize_stream_raw(text):
            # Convertir numpy array en bytes
            audio_bytes = (audio_chunk * 32767).astype(np.int16).tobytes()
            audio_stream.write(audio_bytes)

        # Récupérer les données
        audio_data = audio_stream.getvalue()

        # Appliquer vitesse si nécessaire (simple resampling)
        if speed != 1.0:
            audio_data = self._adjust_speed(audio_data, speed)

        return audio_data

    async def _simple_tts(self, text: str, speed: float) -> bytes:
        """
        TTS simple pour fallback/développement

        Génère un signal audio basique (pour test uniquement)
        """
        # Générer un beep simple (440 Hz pour 0.5s)
        sample_rate = self.sample_rate
        duration = 0.5
        frequency = 440  # A4

        t = np.linspace(0, duration, int(sample_rate * duration))
        audio_signal = np.sin(2 * np.pi * frequency * t)

        # Convertir en int16
        audio_int16 = (audio_signal * 32767).astype(np.int16)

        return audio_int16.tobytes()

    def _adjust_speed(self, audio_data: bytes, speed: float) -> bytes:
        """
        Ajuste la vitesse de l'audio

        Simple resampling (pour une vraie implémentation,
        utiliser librosa.effects.time_stretch)
        """
        # Convertir bytes en numpy array
        audio_array = np.frombuffer(audio_data, dtype=np.int16)

        # Resampling simple
        indices = np.arange(0, len(audio_array), speed)
        resampled = np.interp(indices, np.arange(len(audio_array)), audio_array)

        return resampled.astype(np.int16).tobytes()

    async def synthesize_streaming(self, text: str, speed: float = 1.0):
        """
        Synthèse en streaming (pour WebSocket)

        Génère l'audio chunk par chunk au lieu d'attendre la fin
        """
        if self.model == "simple":
            # Fallback: tout d'un coup
            result = await self.synthesize(text, speed=speed)
            yield result["audio_data"]
        else:
            # Piper supporte le streaming natif
            for audio_chunk in self.model.synthesize_stream_raw(text):
                audio_bytes = (audio_chunk * 32767).astype(np.int16).tobytes()
                yield audio_bytes

    def is_loaded(self) -> bool:
        """Vérifie si le modèle est chargé"""
        return self.model is not None

    def unload_model(self):
        """Décharge le modèle de la mémoire"""
        if self.model and self.model != "simple":
            del self.model
            self.model = None
            logger.info("Modèle TTS déchargé")


# Instance globale
tts_engine = TTSEngine()
