"""
Support multi-room audio pour le client Raspberry Pi
"""
import logging
import asyncio
import base64
import time
from typing import Optional, Callable

logger = logging.getLogger(__name__)


class MultiRoomAudioClient:
    """
    Client pour recevoir et jouer l'audio multi-room synchronisé

    Gère:
    - Réception des broadcasts audio
    - Synchronisation temporelle précise
    - Buffer pour compenser le jitter réseau
    """

    def __init__(self, audio_playback, config):
        """
        Initialise le client multi-room

        Args:
            audio_playback: Instance AudioPlayback pour jouer l'audio
            config: Configuration du client
        """
        self.audio_playback = audio_playback
        self.config = config

        # Buffer pour les broadcasts en attente
        self.pending_broadcasts = []  # [(sync_timestamp, audio_data)]

        # Callback personnalisé
        self.on_broadcast_received: Optional[Callable] = None

        # Statistiques
        self.total_broadcasts = 0
        self.late_playbacks = 0  # Nombre de fois où on était en retard

    async def handle_broadcast_message(self, message: dict):
        """
        Traite un message de broadcast audio reçu via WebSocket

        Args:
            message: Message JSON du serveur
        """
        try:
            msg_type = message.get("type")

            if msg_type != "audio_broadcast":
                return

            data = message.get("data", {})

            group_id = data.get("group_id")
            group_name = data.get("group_name")
            audio_b64 = data.get("audio_base64")
            codec = data.get("codec", "opus")
            sample_rate = data.get("sample_rate", 16000)
            sync_timestamp = data.get("sync_timestamp")
            master_device_id = data.get("master_device_id")

            logger.info(
                f"📢 Broadcast reçu du groupe '{group_name}' "
                f"(codec={codec}, sync={sync_timestamp})"
            )

            # Décoder l'audio
            audio_data = base64.b64decode(audio_b64)

            # Décoder si Opus
            if codec == "opus":
                try:
                    from .audio_codec import AudioCodecManager
                    codec_manager = AudioCodecManager(use_opus=True)
                    audio_data = codec_manager.decode(audio_data, "opus")
                except Exception as e:
                    logger.warning(f"⚠️ Impossible de décoder Opus: {e}")

            # Ajouter au buffer de sync
            await self._schedule_playback(
                audio_data=audio_data,
                sync_timestamp=sync_timestamp,
                sample_rate=sample_rate,
                group_name=group_name
            )

            self.total_broadcasts += 1

            # Callback personnalisé
            if self.on_broadcast_received:
                self.on_broadcast_received(group_name, len(audio_data))

        except Exception as e:
            logger.error(f"❌ Erreur traitement broadcast: {e}")

    async def _schedule_playback(
        self,
        audio_data: bytes,
        sync_timestamp: Optional[float],
        sample_rate: int,
        group_name: str
    ):
        """
        Programme la lecture audio au bon moment pour la synchronisation

        Args:
            audio_data: Données audio PCM16
            sync_timestamp: Timestamp Unix pour jouer
            sample_rate: Taux d'échantillonnage
            group_name: Nom du groupe
        """
        if sync_timestamp is None:
            # Pas de sync, jouer immédiatement
            self.audio_playback.play_audio(audio_data, sample_rate)
            logger.debug("🔊 Lecture immédiate (pas de sync)")
            return

        # Calculer le délai avant la lecture
        current_time = time.time()
        delay = sync_timestamp - current_time

        if delay < 0:
            # On est en retard !
            self.late_playbacks += 1
            logger.warning(
                f"⏰ En retard de {abs(delay)*1000:.0f}ms pour la sync, "
                f"lecture immédiate"
            )
            self.audio_playback.play_audio(audio_data, sample_rate)
            return

        if delay > 5.0:
            # Trop loin dans le futur (probablement une erreur)
            logger.warning(
                f"⚠️ Timestamp de sync trop loin ({delay:.1f}s), "
                f"lecture immédiate"
            )
            self.audio_playback.play_audio(audio_data, sample_rate)
            return

        # Attendre le bon moment
        logger.info(
            f"⏱️  Attente de {delay*1000:.0f}ms pour sync multi-room "
            f"(groupe '{group_name}')"
        )

        await asyncio.sleep(delay)

        # Jouer !
        self.audio_playback.play_audio(audio_data, sample_rate)

        logger.info(
            f"🔊 Lecture synchronisée pour groupe '{group_name}' "
            f"(précision: ~{abs(time.time() - sync_timestamp)*1000:.0f}ms)"
        )

    def set_callback(self, callback: Callable):
        """
        Définit un callback appelé quand un broadcast est reçu

        Args:
            callback: Function(group_name: str, audio_size: int)
        """
        self.on_broadcast_received = callback

    def get_stats(self) -> dict:
        """Retourne les statistiques multi-room"""
        return {
            "total_broadcasts": self.total_broadcasts,
            "late_playbacks": self.late_playbacks,
            "late_percentage": (
                (self.late_playbacks / self.total_broadcasts * 100)
                if self.total_broadcasts > 0
                else 0
            )
        }
