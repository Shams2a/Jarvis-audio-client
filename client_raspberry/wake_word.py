"""
Détection de wake-word locale
"""
import numpy as np
import logging
from collections import deque
from typing import Optional, Callable

from .config import ClientConfig

logger = logging.getLogger(__name__)


class WakeWordDetector:
    """
    Détecteur de wake-word simple basé sur l'énergie vocale

    Note: Pour une version production, utiliser un modèle ML comme:
    - Porcupine (Picovoice) - Recommandé
    - Snowboy (deprecated mais fonctionnel)
    - Mycroft Precise
    - Custom model avec TensorFlow Lite
    """

    def __init__(self, config: ClientConfig):
        self.config = config
        self.sample_rate = config.sample_rate
        self.energy_threshold = config.energy_threshold

        # Buffer circulaire pour stocker 3 secondes d'audio
        self.buffer_size = self.sample_rate * 3
        self.audio_buffer = deque(maxlen=self.buffer_size)

        # État de détection
        self.speech_detected = False
        self.silence_frames = 0
        self.silence_threshold_frames = int((500 / 1000) * (self.sample_rate / 1024))

        # Statistiques
        self.total_detections = 0

        # Callback quand wake-word détecté
        self.on_wake_word: Optional[Callable] = None

    def process_audio_chunk(self, audio_chunk: bytes) -> bool:
        """
        Traite un chunk audio et détecte le wake-word

        Args:
            audio_chunk: Données audio brutes (PCM16)

        Returns:
            True si wake-word détecté, False sinon
        """
        # Calculer l'énergie
        energy = self._calculate_energy(audio_chunk)

        # Détecter la parole
        if energy > self.energy_threshold:
            self.speech_detected = True
            self.silence_frames = 0

            # Ajouter au buffer
            audio_array = np.frombuffer(audio_chunk, dtype=np.int16)
            self.audio_buffer.extend(audio_array)

            logger.debug(f"🎤 Parole détectée (énergie: {energy:.3f})")

        else:
            # Silence détecté
            if self.speech_detected:
                self.silence_frames += 1

                # Si silence assez long, analyser le buffer
                if self.silence_frames >= self.silence_threshold_frames:
                    detected = self._analyze_buffer()
                    self.speech_detected = False
                    self.silence_frames = 0
                    self.audio_buffer.clear()
                    return detected

        return False

    def _calculate_energy(self, audio_chunk: bytes) -> float:
        """
        Calcule l'énergie d'un chunk audio

        Args:
            audio_chunk: Données audio en bytes (PCM16)

        Returns:
            Énergie normalisée entre 0 et 1
        """
        try:
            # Convertir bytes en numpy array (int16)
            audio_data = np.frombuffer(audio_chunk, dtype=np.int16)

            # Normaliser entre -1 et 1
            audio_normalized = audio_data.astype(np.float32) / 32768.0

            # Calculer l'énergie RMS (Root Mean Square)
            energy = np.sqrt(np.mean(audio_normalized ** 2))

            return float(energy)

        except Exception as e:
            logger.error(f"❌ Erreur calcul énergie: {e}")
            return 0.0

    def _analyze_buffer(self) -> bool:
        """
        Analyse le buffer audio pour détecter le wake-word

        Note: Cette implémentation est simplifiée pour démonstration.
        Pour production, remplacer par un vrai modèle ML.

        Recommandations pour production:
        1. Porcupine (Picovoice): Payant mais excellent, modèles personnalisables
        2. Precise (Mycroft): Open-source, nécessite entraînement
        3. TensorFlow Lite custom: Plus de contrôle mais plus complexe

        Returns:
            True si wake-word détecté, False sinon
        """
        buffer_duration_s = len(self.audio_buffer) / self.sample_rate

        # Minimum 0.5s de parole
        if buffer_duration_s < 0.5:
            return False

        # Version simplifiée: considère toute parole entre 0.8s et 2.5s comme wake-word
        # En production, utiliser un modèle ML entraîné
        if 0.8 <= buffer_duration_s <= 2.5:
            self.total_detections += 1

            logger.info(
                f"🎯 Wake-word potentiellement détecté "
                f"(durée: {buffer_duration_s:.2f}s, "
                f"mots: {self.config.wake_words})"
            )

            # Appeler le callback si défini
            if self.on_wake_word:
                try:
                    self.on_wake_word(buffer_duration_s)
                except Exception as e:
                    logger.error(f"❌ Erreur callback wake-word: {e}")

            return True

        return False

    def set_callback(self, callback: Callable):
        """
        Définit la fonction callback pour la détection

        Args:
            callback: Fonction à appeler lors de la détection
        """
        self.on_wake_word = callback

    def reset(self):
        """Réinitialise le détecteur"""
        self.audio_buffer.clear()
        self.speech_detected = False
        self.silence_frames = 0
        logger.debug("🔄 Détecteur wake-word réinitialisé")

    def get_stats(self) -> dict:
        """Retourne les statistiques de détection"""
        return {
            "total_detections": self.total_detections,
            "wake_words": self.config.wake_words,
            "energy_threshold": self.energy_threshold,
            "buffer_duration_ms": int((len(self.audio_buffer) / self.sample_rate) * 1000),
            "speech_detected": self.speech_detected
        }


class PorcupineWakeWordDetector:
    """
    Détecteur de wake-word utilisant Porcupine (Picovoice)

    Installation:
        pip install pvporcupine

    Note: Nécessite une clé API gratuite de Picovoice
    https://console.picovoice.ai/
    """

    def __init__(self, config: ClientConfig, access_key: str):
        self.config = config
        self.access_key = access_key
        self.porcupine = None
        self.on_wake_word: Optional[Callable] = None
        self.frame_buffer = []
        self.total_detections = 0

        try:
            import pvporcupine
            self.pvporcupine = pvporcupine
        except ImportError:
            logger.error(
                "❌ pvporcupine non installé. "
                "Installez avec: pip install pvporcupine"
            )
            raise

    def initialize(self, keywords: Optional[list[str]] = None) -> bool:
        """
        Initialise Porcupine

        Args:
            keywords: Liste de wake-words (ex: ["jarvis", "alexa"])

        Returns:
            True si succès, False sinon
        """
        try:
            if keywords is None:
                keywords = self.config.wake_words

            self.porcupine = self.pvporcupine.create(
                access_key=self.access_key,
                keywords=keywords
            )

            logger.info(f"✅ Porcupine initialisé avec mots-clés: {keywords}")
            logger.info(f"   Frame length: {self.porcupine.frame_length}")
            logger.info(f"   Sample rate: {self.porcupine.sample_rate} Hz")
            return True

        except Exception as e:
            logger.error(f"❌ Erreur initialisation Porcupine: {e}")
            return False

    def process_audio_chunk(self, audio_chunk: bytes) -> bool:
        """
        Traite un chunk audio

        Args:
            audio_chunk: Audio PCM16

        Returns:
            True si wake-word détecté
        """
        if not self.porcupine:
            logger.error("❌ Porcupine non initialisé")
            return False

        try:
            # Convertir en int16 array
            pcm = np.frombuffer(audio_chunk, dtype=np.int16)

            # Ajouter au buffer
            self.frame_buffer.extend(pcm)

            frame_length = self.porcupine.frame_length
            detected = False

            # Traiter tous les frames complets dans le buffer
            while len(self.frame_buffer) >= frame_length:
                # Extraire un frame
                frame = self.frame_buffer[:frame_length]
                self.frame_buffer = self.frame_buffer[frame_length:]

                # Traiter avec Porcupine
                keyword_index = self.porcupine.process(frame)

                if keyword_index >= 0:
                    detected_keyword = self.config.wake_words[keyword_index] if keyword_index < len(self.config.wake_words) else "unknown"
                    self.total_detections += 1

                    logger.info(
                        f"🎯 Wake-word détecté: {detected_keyword} "
                        f"(total: {self.total_detections})"
                    )

                    if self.on_wake_word:
                        self.on_wake_word(detected_keyword)

                    detected = True

            return detected

        except Exception as e:
            logger.error(f"❌ Erreur traitement Porcupine: {e}")
            return False

    def set_callback(self, callback: Callable):
        """Définit le callback de détection"""
        self.on_wake_word = callback

    def reset(self):
        """Réinitialise le buffer"""
        self.frame_buffer = []

    def get_stats(self) -> dict:
        """Retourne les statistiques"""
        return {
            "total_detections": self.total_detections,
            "wake_words": self.config.wake_words,
            "buffer_size": len(self.frame_buffer),
            "frame_length": self.porcupine.frame_length if self.porcupine else 0,
        }

    def close(self):
        """Libère les ressources"""
        if self.porcupine:
            self.porcupine.delete()
            self.porcupine = None
            logger.info("🔌 Porcupine fermé")
