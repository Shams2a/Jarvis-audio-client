"""
Voice Activity Detection (VAD) pour détection automatique de fin de parole
"""
import numpy as np
import logging
from collections import deque
from typing import Optional, Callable

logger = logging.getLogger(__name__)


class WebRTCVAD:
    """
    VAD utilisant la bibliothèque WebRTC

    Installation:
        pip install webrtcvad

    Avantages:
    - Très précis et optimisé
    - Faible latence
    - Testé en production
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        frame_duration_ms: int = 30,
        aggressiveness: int = 2
    ):
        """
        Initialise WebRTC VAD

        Args:
            sample_rate: Taux d'échantillonnage (8000, 16000, 32000, 48000)
            frame_duration_ms: Durée d'une frame (10, 20, 30 ms)
            aggressiveness: Niveau d'agressivité (0-3, 3 = plus agressif)
        """
        try:
            import webrtcvad
            self.vad = webrtcvad.Vad(aggressiveness)
        except ImportError:
            logger.error(
                "❌ webrtcvad non installé. "
                "Installez avec: pip install webrtcvad"
            )
            raise

        self.sample_rate = sample_rate
        self.frame_duration_ms = frame_duration_ms
        self.frame_size = int(sample_rate * frame_duration_ms / 1000)

        # Vérifier que le sample_rate est supporté
        if sample_rate not in [8000, 16000, 32000, 48000]:
            raise ValueError(f"Sample rate {sample_rate} non supporté par WebRTC VAD")

        logger.info(
            f"✅ WebRTC VAD initialisé "
            f"(rate={sample_rate}Hz, frame={frame_duration_ms}ms, "
            f"aggressiveness={aggressiveness})"
        )

    def is_speech(self, audio_chunk: bytes) -> bool:
        """
        Détermine si un chunk audio contient de la parole

        Args:
            audio_chunk: Audio PCM16

        Returns:
            True si parole détectée, False sinon
        """
        try:
            # WebRTC VAD attend une taille de frame spécifique
            expected_size = self.frame_size * 2  # *2 car PCM16 = 2 bytes/sample

            if len(audio_chunk) != expected_size:
                # Padder ou tronquer si nécessaire
                if len(audio_chunk) < expected_size:
                    audio_chunk = audio_chunk + b'\x00' * (expected_size - len(audio_chunk))
                else:
                    audio_chunk = audio_chunk[:expected_size]

            return self.vad.is_speech(audio_chunk, self.sample_rate)

        except Exception as e:
            logger.error(f"❌ Erreur WebRTC VAD: {e}")
            return False


class SimpleVAD:
    """
    VAD simple basé sur l'énergie du signal

    Alternative si WebRTC VAD n'est pas disponible
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        energy_threshold: float = 0.02,
        freq_threshold: float = 185.0
    ):
        """
        Initialise le VAD simple

        Args:
            sample_rate: Taux d'échantillonnage
            energy_threshold: Seuil d'énergie pour détecter la parole
            freq_threshold: Seuil de fréquence dominante (Hz)
        """
        self.sample_rate = sample_rate
        self.energy_threshold = energy_threshold
        self.freq_threshold = freq_threshold

        logger.info(
            f"✅ Simple VAD initialisé "
            f"(energy_threshold={energy_threshold}, freq_threshold={freq_threshold})"
        )

    def is_speech(self, audio_chunk: bytes) -> bool:
        """
        Détermine si un chunk audio contient de la parole

        Args:
            audio_chunk: Audio PCM16

        Returns:
            True si parole détectée, False sinon
        """
        try:
            # Convertir en numpy array
            audio_data = np.frombuffer(audio_chunk, dtype=np.int16)
            audio_normalized = audio_data.astype(np.float32) / 32768.0

            # Calculer l'énergie RMS
            energy = np.sqrt(np.mean(audio_normalized ** 2))

            # Calculer la fréquence dominante via FFT
            fft = np.fft.rfft(audio_normalized)
            freqs = np.fft.rfftfreq(len(audio_normalized), 1 / self.sample_rate)

            # Trouver le pic de fréquence
            magnitude = np.abs(fft)
            peak_freq = freqs[np.argmax(magnitude)]

            # Parole si énergie suffisante ET fréquence dans la plage vocale
            is_speech = (
                energy > self.energy_threshold and
                85 < peak_freq < 300  # Plage typique de la voix humaine
            )

            return is_speech

        except Exception as e:
            logger.error(f"❌ Erreur Simple VAD: {e}")
            return False


class VADProcessor:
    """
    Processeur VAD avec logique de détection de début/fin de parole
    """

    def __init__(
        self,
        vad: Optional[WebRTCVAD] = None,
        sample_rate: int = 16000,
        silence_duration_ms: int = 800,
        speech_duration_ms: int = 300
    ):
        """
        Initialise le processeur VAD

        Args:
            vad: Instance de VAD (WebRTCVAD ou SimpleVAD)
            sample_rate: Taux d'échantillonnage
            silence_duration_ms: Durée de silence pour fin de parole
            speech_duration_ms: Durée minimale de parole pour début
        """
        # Utiliser WebRTC VAD par défaut, fallback sur SimpleVAD
        if vad is None:
            try:
                self.vad = WebRTCVAD(sample_rate=sample_rate)
            except Exception:
                logger.warning("⚠️ WebRTC VAD non disponible, utilisation Simple VAD")
                self.vad = SimpleVAD(sample_rate=sample_rate)
        else:
            self.vad = vad

        self.sample_rate = sample_rate
        self.silence_duration_ms = silence_duration_ms
        self.speech_duration_ms = speech_duration_ms

        # État
        self.is_speaking = False
        self.speech_frames = 0
        self.silence_frames = 0

        # Historique pour lissage
        self.history_size = 10
        self.speech_history = deque(maxlen=self.history_size)

        # Callback
        self.on_speech_start: Optional[Callable] = None
        self.on_speech_end: Optional[Callable] = None

        logger.info(
            f"✅ VAD Processor initialisé "
            f"(silence={silence_duration_ms}ms, speech={speech_duration_ms}ms)"
        )

    def process_audio_chunk(self, audio_chunk: bytes) -> dict:
        """
        Traite un chunk audio et détecte début/fin de parole

        Args:
            audio_chunk: Audio PCM16

        Returns:
            Dict avec statut: {
                'is_speech': bool,
                'speech_started': bool,
                'speech_ended': bool,
                'is_speaking': bool
            }
        """
        # Détecter la parole dans ce chunk
        is_speech = self.vad.is_speech(audio_chunk)

        # Ajouter à l'historique pour lissage
        self.speech_history.append(is_speech)

        # Décision lissée (majorité sur les dernières frames)
        smoothed_speech = sum(self.speech_history) > len(self.speech_history) / 2

        speech_started = False
        speech_ended = False

        if smoothed_speech:
            self.speech_frames += 1
            self.silence_frames = 0

            # Début de parole détecté
            if not self.is_speaking and self.speech_frames >= self._ms_to_frames(self.speech_duration_ms):
                self.is_speaking = True
                speech_started = True
                logger.debug("🎤 Début de parole détecté")

                if self.on_speech_start:
                    self.on_speech_start()

        else:
            self.silence_frames += 1
            self.speech_frames = 0

            # Fin de parole détectée
            if self.is_speaking and self.silence_frames >= self._ms_to_frames(self.silence_duration_ms):
                self.is_speaking = False
                speech_ended = True
                logger.debug("🛑 Fin de parole détectée")

                if self.on_speech_end:
                    self.on_speech_end()

        return {
            'is_speech': smoothed_speech,
            'speech_started': speech_started,
            'speech_ended': speech_ended,
            'is_speaking': self.is_speaking
        }

    def _ms_to_frames(self, duration_ms: int) -> int:
        """Convertit des millisecondes en nombre de frames"""
        # Approximation basée sur 30ms par frame (typique pour WebRTC VAD)
        return int(duration_ms / 30)

    def reset(self):
        """Réinitialise l'état du VAD"""
        self.is_speaking = False
        self.speech_frames = 0
        self.silence_frames = 0
        self.speech_history.clear()
        logger.debug("🔄 VAD Processor réinitialisé")

    def set_callbacks(
        self,
        on_speech_start: Optional[Callable] = None,
        on_speech_end: Optional[Callable] = None
    ):
        """Définit les callbacks pour début/fin de parole"""
        self.on_speech_start = on_speech_start
        self.on_speech_end = on_speech_end

    def get_stats(self) -> dict:
        """Retourne les statistiques du VAD"""
        return {
            'is_speaking': self.is_speaking,
            'speech_frames': self.speech_frames,
            'silence_frames': self.silence_frames,
            'silence_duration_ms': self.silence_duration_ms,
            'speech_duration_ms': self.speech_duration_ms,
        }
