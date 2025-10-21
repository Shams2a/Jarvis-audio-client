"""
Service de détection de wake-word local
"""
import asyncio
import numpy as np
from typing import Optional, Callable
import logging
from collections import deque

logger = logging.getLogger(__name__)


class WakeWordDetector:
    """
    Détecteur de wake-word simple basé sur l'énergie vocale
    Pour une version production, utiliser un modèle ML comme Porcupine ou Snowboy
    """

    def __init__(
        self,
        wake_words: list[str] = None,
        sample_rate: int = 16000,
        energy_threshold: float = 0.05,
        silence_duration_ms: int = 500,
    ):
        """
        Initialise le détecteur de wake-word

        Args:
            wake_words: Liste de wake-words à détecter (ex: ["jarvis", "hey jarvis"])
            sample_rate: Taux d'échantillonnage
            energy_threshold: Seuil d'énergie pour détecter la parole
            silence_duration_ms: Durée de silence avant de considérer la fin de commande
        """
        self.wake_words = wake_words or ["jarvis"]
        self.sample_rate = sample_rate
        self.energy_threshold = energy_threshold
        self.silence_duration_ms = silence_duration_ms

        # Buffer pour l'audio circulant
        self.audio_buffer = deque(maxlen=int(sample_rate * 3))  # 3 secondes max

        # État de détection
        self.is_listening = False
        self.speech_detected = False
        self.silence_frames = 0
        self.silence_threshold_frames = int(
            (silence_duration_ms / 1000) * (sample_rate / 512)
        )

        # Statistiques
        self.total_detections = 0
        self.false_positives = 0

        # Callback quand wake-word détecté
        self.on_wake_word_callback: Optional[Callable] = None

    def set_callback(self, callback: Callable):
        """Définit la fonction à appeler quand le wake-word est détecté"""
        self.on_wake_word_callback = callback

    def calculate_energy(self, audio_chunk: bytes) -> float:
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

    async def process_audio_chunk(self, audio_chunk: bytes, device_id: str) -> bool:
        """
        Traite un chunk audio et détecte le wake-word

        Args:
            audio_chunk: Données audio brutes
            device_id: ID de l'appareil

        Returns:
            True si wake-word détecté, False sinon
        """
        # Calculer l'énergie
        energy = self.calculate_energy(audio_chunk)

        # Détecter la parole (énergie au-dessus du seuil)
        if energy > self.energy_threshold:
            self.speech_detected = True
            self.silence_frames = 0

            # Ajouter au buffer
            self.audio_buffer.extend(audio_chunk)

            logger.debug(f"🎤 Parole détectée (énergie: {energy:.3f})")

        else:
            # Silence détecté
            if self.speech_detected:
                self.silence_frames += 1

                # Si silence assez long, analyser le buffer
                if self.silence_frames >= self.silence_threshold_frames:
                    detected = await self._analyze_buffer(device_id)
                    self.speech_detected = False
                    self.silence_frames = 0
                    self.audio_buffer.clear()
                    return detected

        return False

    async def _analyze_buffer(self, device_id: str) -> bool:
        """
        Analyse le buffer audio pour détecter le wake-word

        Note: Cette implémentation est simplifiée.
        Pour production, utiliser un modèle ML entraîné.
        """
        if len(self.audio_buffer) < self.sample_rate * 0.5:  # Minimum 0.5 sec
            return False

        # Pour cette version simplifiée, on considère que toute parole
        # suffisamment longue (> 0.5s) est un wake-word
        # En production, utiliser un modèle ML comme:
        # - Porcupine (Picovoice)
        # - Snowboy
        # - Custom model avec TensorFlow Lite

        buffer_duration_s = len(self.audio_buffer) / self.sample_rate

        # Simuler une détection basique (à remplacer par un vrai modèle)
        if 0.8 <= buffer_duration_s <= 2.5:  # Durée typique d'un wake-word
            self.total_detections += 1

            logger.info(
                f"🎯 Wake-word potentiellement détecté sur appareil {device_id} "
                f"(durée: {buffer_duration_s:.2f}s)"
            )

            # Appeler le callback si défini
            if self.on_wake_word_callback:
                try:
                    await self.on_wake_word_callback(device_id, buffer_duration_s)
                except Exception as e:
                    logger.error(f"❌ Erreur callback wake-word: {e}")

            return True

        return False

    def get_stats(self) -> dict:
        """Retourne les statistiques de détection"""
        return {
            "total_detections": self.total_detections,
            "false_positives": self.false_positives,
            "is_listening": self.is_listening,
            "speech_detected": self.speech_detected,
            "buffer_size_ms": int((len(self.audio_buffer) / self.sample_rate) * 1000),
            "energy_threshold": self.energy_threshold,
            "wake_words": self.wake_words,
        }

    def reset(self):
        """Réinitialise le détecteur"""
        self.audio_buffer.clear()
        self.speech_detected = False
        self.silence_frames = 0
        logger.info("🔄 Détecteur wake-word réinitialisé")


class WakeWordManager:
    """Gestionnaire de détecteurs de wake-word pour plusieurs appareils"""

    def __init__(self):
        self.detectors: dict[str, WakeWordDetector] = {}

    def create_detector(
        self,
        device_id: str,
        wake_words: list[str] = None,
        sample_rate: int = 16000,
    ) -> WakeWordDetector:
        """Crée un détecteur pour un appareil"""
        if device_id in self.detectors:
            logger.warning(f"⚠️ Détecteur {device_id} existe déjà")
            return self.detectors[device_id]

        detector = WakeWordDetector(
            wake_words=wake_words,
            sample_rate=sample_rate,
        )
        self.detectors[device_id] = detector
        logger.info(f"✅ Détecteur wake-word créé pour {device_id}")
        return detector

    def get_detector(self, device_id: str) -> Optional[WakeWordDetector]:
        """Récupère un détecteur"""
        return self.detectors.get(device_id)

    def remove_detector(self, device_id: str):
        """Supprime un détecteur"""
        if device_id in self.detectors:
            del self.detectors[device_id]
            logger.info(f"🗑️ Détecteur {device_id} supprimé")

    def get_all_stats(self) -> dict:
        """Retourne les stats de tous les détecteurs"""
        return {
            device_id: detector.get_stats()
            for device_id, detector in self.detectors.items()
        }
