"""
Service de buffering intelligent pour l'audio
"""
import asyncio
import time
from collections import deque
from typing import Optional, Callable
import logging

logger = logging.getLogger(__name__)


class AudioBuffer:
    """Buffer intelligent pour gérer la latence audio"""

    def __init__(
        self,
        target_latency_ms: int = 200,
        min_buffer_size: int = 5,
        max_buffer_size: int = 50,
        sample_rate: int = 16000,
    ):
        """
        Initialise le buffer audio

        Args:
            target_latency_ms: Latence cible en millisecondes
            min_buffer_size: Taille minimale du buffer (nombre de chunks)
            max_buffer_size: Taille maximale du buffer (nombre de chunks)
            sample_rate: Taux d'échantillonnage en Hz
        """
        self.target_latency_ms = target_latency_ms
        self.min_buffer_size = min_buffer_size
        self.max_buffer_size = max_buffer_size
        self.sample_rate = sample_rate

        # Buffer circulaire pour les données audio
        self.buffer = deque(maxlen=max_buffer_size)

        # Statistiques
        self.total_received = 0
        self.total_played = 0
        self.buffer_underruns = 0  # Nombre de fois où le buffer était vide
        self.buffer_overruns = 0   # Nombre de fois où le buffer était plein

        # Gestion de la latence adaptative
        self.current_latency_ms = 0
        self.latency_measurements = deque(maxlen=100)

        self.is_playing = False
        self.lock = asyncio.Lock()

    async def add_chunk(self, audio_chunk: bytes, timestamp: Optional[float] = None):
        """
        Ajoute un chunk audio au buffer

        Args:
            audio_chunk: Données audio brutes
            timestamp: Timestamp optionnel pour mesurer la latence
        """
        async with self.lock:
            if len(self.buffer) >= self.max_buffer_size:
                # Buffer plein, supprimer le chunk le plus ancien
                self.buffer.popleft()
                self.buffer_overruns += 1
                logger.warning(f"⚠️ Buffer overrun (total: {self.buffer_overruns})")

            chunk_data = {
                "data": audio_chunk,
                "timestamp": timestamp or time.time(),
                "size": len(audio_chunk),
            }

            self.buffer.append(chunk_data)
            self.total_received += 1

    async def get_chunk(self) -> Optional[bytes]:
        """
        Récupère un chunk audio du buffer

        Returns:
            Données audio ou None si le buffer est vide
        """
        async with self.lock:
            # Attendre d'avoir au moins min_buffer_size chunks avant de commencer
            if not self.is_playing and len(self.buffer) < self.min_buffer_size:
                return None

            if len(self.buffer) == 0:
                self.buffer_underruns += 1
                logger.warning(f"⚠️ Buffer underrun (total: {self.buffer_underruns})")
                self.is_playing = False
                return None

            self.is_playing = True
            chunk = self.buffer.popleft()

            # Calculer la latence
            latency_ms = (time.time() - chunk["timestamp"]) * 1000
            self.latency_measurements.append(latency_ms)
            self.current_latency_ms = sum(self.latency_measurements) / len(self.latency_measurements)

            self.total_played += 1

            return chunk["data"]

    async def adjust_buffer_size(self):
        """Ajuste dynamiquement la taille du buffer selon la latence"""
        if len(self.latency_measurements) < 10:
            return

        avg_latency = self.current_latency_ms

        # Si la latence est trop élevée, réduire le buffer
        if avg_latency > self.target_latency_ms * 1.5:
            new_min = max(3, self.min_buffer_size - 1)
            if new_min != self.min_buffer_size:
                self.min_buffer_size = new_min
                logger.info(f"📉 Réduction min_buffer_size à {self.min_buffer_size}")

        # Si on a trop de underruns, augmenter le buffer
        elif self.buffer_underruns > 5 and len(self.latency_measurements) > 20:
            new_min = min(self.max_buffer_size - 5, self.min_buffer_size + 1)
            if new_min != self.min_buffer_size:
                self.min_buffer_size = new_min
                self.buffer_underruns = 0  # Reset counter
                logger.info(f"📈 Augmentation min_buffer_size à {self.min_buffer_size}")

    def get_stats(self) -> dict:
        """Retourne les statistiques du buffer"""
        return {
            "buffer_size": len(self.buffer),
            "min_buffer_size": self.min_buffer_size,
            "max_buffer_size": self.max_buffer_size,
            "total_received": self.total_received,
            "total_played": self.total_played,
            "buffer_underruns": self.buffer_underruns,
            "buffer_overruns": self.buffer_overruns,
            "current_latency_ms": round(self.current_latency_ms, 2),
            "target_latency_ms": self.target_latency_ms,
            "is_playing": self.is_playing,
        }

    async def clear(self):
        """Vide le buffer"""
        async with self.lock:
            self.buffer.clear()
            self.is_playing = False
            logger.info("🧹 Buffer audio vidé")


class AudioBufferManager:
    """Gestionnaire de buffers audio pour plusieurs streams"""

    def __init__(self):
        self.buffers: dict[str, AudioBuffer] = {}

    def create_buffer(
        self,
        stream_id: str,
        target_latency_ms: int = 200,
        sample_rate: int = 16000,
    ) -> AudioBuffer:
        """Crée un nouveau buffer pour un stream"""
        if stream_id in self.buffers:
            logger.warning(f"⚠️ Buffer {stream_id} existe déjà, réutilisation")
            return self.buffers[stream_id]

        buffer = AudioBuffer(
            target_latency_ms=target_latency_ms,
            sample_rate=sample_rate,
        )
        self.buffers[stream_id] = buffer
        logger.info(f"✅ Buffer créé pour stream {stream_id}")
        return buffer

    def get_buffer(self, stream_id: str) -> Optional[AudioBuffer]:
        """Récupère un buffer existant"""
        return self.buffers.get(stream_id)

    async def remove_buffer(self, stream_id: str):
        """Supprime un buffer"""
        if stream_id in self.buffers:
            await self.buffers[stream_id].clear()
            del self.buffers[stream_id]
            logger.info(f"🗑️ Buffer {stream_id} supprimé")

    def get_all_stats(self) -> dict:
        """Retourne les stats de tous les buffers"""
        return {
            stream_id: buffer.get_stats()
            for stream_id, buffer in self.buffers.items()
        }
