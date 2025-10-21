"""
Point d'entrée principal du client audio Raspberry Pi pour Jarvis
"""
import asyncio
import logging
import signal
import sys
from typing import Optional

from .config import ClientConfig
from .pairing import PairingManager
from .audio_capture import AudioCapture
from .audio_playback import AudioPlayback
from .voice_client import VoiceClient
from .wake_word import WakeWordDetector
from .vad import VADProcessor
from .audio_codec import AudioCodecManager
from .multi_room import MultiRoomAudioClient

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("/var/log/jarvis_client.log")
    ]
)
logger = logging.getLogger(__name__)


class JarvisAudioClient:
    """Client audio principal pour Raspberry Pi"""

    def __init__(self, config: ClientConfig):
        self.config = config

        # Composants
        self.pairing_manager = PairingManager(config)
        self.audio_capture = AudioCapture(config)
        self.audio_playback = AudioPlayback(config)
        self.voice_client = VoiceClient(config)
        self.wake_word_detector: Optional[WakeWordDetector] = None
        self.vad_processor: Optional[VADProcessor] = None
        self.audio_codec: Optional[AudioCodecManager] = None
        self.multi_room_client: Optional[MultiRoomAudioClient] = None

        # État
        self.is_running = False
        self.is_listening = False
        self.audio_buffer = []
        self.vad_enabled = True  # VAD activé par défaut pour meilleure détection

    async def initialize(self) -> bool:
        """
        Initialise le client

        Returns:
            True si succès, False sinon
        """
        logger.info("🚀 Initialisation du client audio Jarvis...")

        # Vérifier le pairing
        if not self.config.is_paired:
            logger.warning("⚠️ Appareil non appairé")
            logger.info("Exécutez d'abord: jarvis-client --pair")
            return False

        # Initialiser la capture audio
        if not self.audio_capture.initialize():
            return False

        # Initialiser le playback
        if not self.audio_playback.initialize():
            return False

        # Initialiser le détecteur de wake-word si activé
        if self.config.enable_wake_word:
            # Utiliser Porcupine si configuré, sinon détection basique
            if self.config.use_porcupine and self.config.porcupine_access_key:
                try:
                    from .wake_word import PorcupineWakeWordDetector
                    self.wake_word_detector = PorcupineWakeWordDetector(
                        self.config,
                        self.config.porcupine_access_key
                    )
                    if self.wake_word_detector.initialize():
                        self.wake_word_detector.set_callback(self._on_wake_word_detected)
                        logger.info(f"🎯 Détecteur Porcupine activé: {self.config.wake_words}")
                    else:
                        logger.error("❌ Échec initialisation Porcupine, utilisation détection basique")
                        self.wake_word_detector = WakeWordDetector(self.config)
                        self.wake_word_detector.set_callback(self._on_wake_word_detected)
                except Exception as e:
                    logger.error(f"❌ Erreur Porcupine: {e}, utilisation détection basique")
                    self.wake_word_detector = WakeWordDetector(self.config)
                    self.wake_word_detector.set_callback(self._on_wake_word_detected)
            else:
                self.wake_word_detector = WakeWordDetector(self.config)
                self.wake_word_detector.set_callback(self._on_wake_word_detected)
                logger.info(f"🎯 Détecteur wake-word basique activé: {self.config.wake_words}")

        # Initialiser le VAD pour détection automatique de fin de parole
        if self.vad_enabled:
            try:
                self.vad_processor = VADProcessor(
                    sample_rate=self.config.sample_rate,
                    silence_duration_ms=800,  # 800ms de silence = fin de parole
                    speech_duration_ms=300     # 300ms de parole = début confirmé
                )
                self.vad_processor.set_callbacks(
                    on_speech_start=None,  # Pas besoin, géré par wake-word
                    on_speech_end=self._on_speech_end
                )
                logger.info("🎙️ VAD (Voice Activity Detection) activé")
            except Exception as e:
                logger.warning(f"⚠️ VAD non disponible: {e}")
                self.vad_enabled = False

        # Initialiser le codec audio (Opus)
        if self.config.use_opus_compression:
            try:
                self.audio_codec = AudioCodecManager(
                    sample_rate=self.config.sample_rate,
                    channels=self.config.channels,
                    use_opus=True
                )
                logger.info(f"🗜️ Codec audio: {self.audio_codec.get_codec_name()}")
            except Exception as e:
                logger.warning(f"⚠️ Codec Opus non disponible, utilisation PCM16: {e}")
                self.audio_codec = AudioCodecManager(
                    sample_rate=self.config.sample_rate,
                    channels=self.config.channels,
                    use_opus=False
                )

        # Initialiser le client multi-room
        self.multi_room_client = MultiRoomAudioClient(
            audio_playback=self.audio_playback,
            config=self.config
        )
        self.multi_room_client.set_callback(self._on_multiroom_broadcast)
        logger.info("🏠 Client multi-room initialisé")

        # Configurer les callbacks
        self._setup_callbacks()

        logger.info("✅ Client initialisé avec succès")
        return True

    def _setup_callbacks(self):
        """Configure les callbacks entre composants"""

        # Callback capture audio -> traitement
        self.audio_capture.set_callback(self._on_audio_captured)

        # Callbacks WebSocket
        self.voice_client.set_tts_callback(self._on_tts_received)
        self.voice_client.set_stt_callback(self._on_stt_result)
        self.voice_client.set_error_callback(self._on_error)
        self.voice_client.set_broadcast_callback(self._on_broadcast_message)

    async def _on_broadcast_message(self, message: dict):
        """
        Callback appelé quand un broadcast multi-room est reçu via WebSocket

        Args:
            message: Message de broadcast
        """
        if self.multi_room_client:
            await self.multi_room_client.handle_broadcast_message(message)

    def _on_audio_captured(self, audio_chunk: bytes):
        """
        Callback appelé quand un chunk audio est capturé

        Args:
            audio_chunk: Données audio brutes
        """
        # Si wake-word activé, le traiter d'abord
        if self.wake_word_detector and not self.is_listening:
            wake_word_detected = self.wake_word_detector.process_audio_chunk(audio_chunk)

            if wake_word_detected:
                # Wake-word détecté, commencer l'écoute
                logger.info("🎤 Wake-word détecté, début de l'écoute...")
                self.is_listening = True
                self.audio_buffer = []

        # Si en mode écoute, envoyer au serveur
        if self.is_listening:
            # Ajouter au buffer local
            self.audio_buffer.append(audio_chunk)

            # Compresser avec Opus si disponible
            if self.audio_codec:
                encoded_audio, codec_name = self.audio_codec.encode(audio_chunk)
            else:
                encoded_audio, codec_name = audio_chunk, "pcm16"

            # Envoyer au serveur via WebSocket
            asyncio.create_task(
                self.voice_client.send_audio_chunk(encoded_audio, codec_name)
            )

            # Utiliser VAD pour détecter la fin de parole automatiquement
            if self.vad_enabled and self.vad_processor:
                vad_result = self.vad_processor.process_audio_chunk(audio_chunk)

                # Le callback _on_speech_end sera appelé automatiquement
                # quand le VAD détecte la fin de parole

            else:
                # Fallback: arrêter après 5 secondes si VAD non disponible
                buffer_duration = len(self.audio_buffer) * len(audio_chunk) / (
                    self.config.sample_rate * 2
                )  # *2 car PCM16 = 2 bytes/sample

                if buffer_duration > 5.0:
                    self._stop_listening()

    def _on_wake_word_detected(self, duration: float):
        """
        Callback appelé quand le wake-word est détecté

        Args:
            duration: Durée de la parole détectée
        """
        logger.info(f"🎯 Wake-word détecté! (durée: {duration:.2f}s)")
        # L'écoute est déjà activée dans _on_audio_captured

        # Réinitialiser le VAD pour commencer une nouvelle session
        if self.vad_processor:
            self.vad_processor.reset()

    def _on_speech_end(self):
        """Callback appelé par le VAD quand la parole se termine"""
        logger.info("🛑 Fin de parole détectée par VAD")
        self._stop_listening()

    def _stop_listening(self):
        """Arrête l'écoute et envoie l'audio au serveur"""
        if not self.is_listening:
            return

        logger.info("🛑 Fin de l'écoute, envoi pour transcription...")

        # Signaler la fin de l'audio
        asyncio.create_task(self.voice_client.send_audio_end())

        # Réinitialiser
        self.is_listening = False
        self.audio_buffer = []

        # Réinitialiser le détecteur de wake-word
        if self.wake_word_detector:
            self.wake_word_detector.reset()

    def _on_stt_result(self, text: str):
        """
        Callback appelé quand un résultat STT est reçu

        Args:
            text: Texte transcrit
        """
        logger.info(f"📝 Transcription: {text}")
        # Ici vous pouvez ajouter la logique pour traiter la commande
        # Par exemple, envoyer au service-decision

    def _on_tts_received(self, audio_base64: str, sample_rate: int):
        """
        Callback appelé quand de l'audio TTS est reçu

        Args:
            audio_base64: Audio encodé en base64
            sample_rate: Taux d'échantillonnage
        """
        logger.info("🔊 Audio TTS reçu, lecture...")

        # Jouer l'audio
        self.audio_playback.play_audio_base64(audio_base64, sample_rate)

    def _on_error(self, error: str):
        """
        Callback appelé en cas d'erreur

        Args:
            error: Message d'erreur
        """
        logger.error(f"❌ Erreur: {error}")

    def _on_multiroom_broadcast(self, group_name: str, audio_size: int):
        """
        Callback appelé quand un broadcast multi-room est reçu

        Args:
            group_name: Nom du groupe
            audio_size: Taille de l'audio en bytes
        """
        logger.info(f"📢 Broadcast reçu du groupe '{group_name}' ({audio_size} bytes)")

    async def start(self):
        """Démarre le client"""
        logger.info("▶️  Démarrage du client audio...")

        self.is_running = True

        # Démarrer la capture audio
        self.audio_capture.start()

        # Démarrer le playback
        self.audio_playback.start()

        # Démarrer le client WebSocket (avec auto-reconnect)
        voice_task = asyncio.create_task(self.voice_client.run())

        # Démarrer le heartbeat
        heartbeat_task = asyncio.create_task(self._heartbeat_loop())

        logger.info("✅ Client démarré avec succès")
        logger.info(f"🎤 En attente du wake-word: {self.config.wake_words}")

        # Attendre les tasks
        try:
            await asyncio.gather(voice_task, heartbeat_task)
        except asyncio.CancelledError:
            logger.info("🛑 Arrêt du client...")

    async def stop(self):
        """Arrête le client"""
        logger.info("🛑 Arrêt du client...")

        self.is_running = False

        # Arrêter la capture
        self.audio_capture.stop()

        # Arrêter le playback
        self.audio_playback.stop()

        # Déconnecter le WebSocket
        await self.voice_client.disconnect()

        # Fermer les ressources
        self.audio_capture.close()
        self.audio_playback.close()

        logger.info("✅ Client arrêté proprement")

    async def _heartbeat_loop(self):
        """Boucle de heartbeat périodique"""
        import requests

        while self.is_running:
            try:
                # Attendre l'intervalle
                await asyncio.sleep(self.config.heartbeat_interval)

                # Envoyer heartbeat au service-devices
                url = f"{self.config.devices_url}/devices/{self.config.device_id}/heartbeat"
                headers = {"Authorization": f"Bearer {self.config.device_token}"}

                # Utiliser asyncio pour ne pas bloquer
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None,
                    lambda: requests.post(url, headers=headers, timeout=5)
                )

                logger.debug("💓 Heartbeat envoyé")

            except Exception as e:
                logger.debug(f"Erreur heartbeat: {e}")


async def main():
    """Point d'entrée principal"""
    # Charger la configuration
    config = ClientConfig.load()

    # Créer le client
    client = JarvisAudioClient(config)

    # Gérer les signaux d'arrêt
    def signal_handler(sig, frame):
        logger.info("🛑 Signal d'arrêt reçu")
        asyncio.create_task(client.stop())
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Initialiser
    if not await client.initialize():
        logger.error("❌ Échec de l'initialisation")
        sys.exit(1)

    # Démarrer
    await client.start()


if __name__ == "__main__":
    asyncio.run(main())
