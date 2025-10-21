"""
Module de capture audio depuis le microphone
"""
import pyaudio
import logging
import threading
import queue
from typing import Optional, Callable

from .config import ClientConfig

logger = logging.getLogger(__name__)


class AudioCapture:
    """Gestionnaire de capture audio depuis le microphone"""

    def __init__(self, config: ClientConfig):
        self.config = config
        self.audio = None
        self.stream = None
        self.is_recording = False
        self.audio_queue = queue.Queue()
        self.capture_thread: Optional[threading.Thread] = None

        # Callback pour traiter l'audio capturé
        self.on_audio_chunk: Optional[Callable[[bytes], None]] = None

    def initialize(self) -> bool:
        """
        Initialise PyAudio et le stream de capture

        Returns:
            True si succès, False sinon
        """
        try:
            self.audio = pyaudio.PyAudio()

            # Afficher les périphériques disponibles
            self._list_audio_devices()

            # Ouvrir le stream de capture
            self.stream = self.audio.open(
                format=pyaudio.paInt16,
                channels=self.config.channels,
                rate=self.config.sample_rate,
                input=True,
                frames_per_buffer=self.config.chunk_size,
                stream_callback=self._audio_callback
            )

            logger.info(
                f"🎤 Capture audio initialisée "
                f"(rate={self.config.sample_rate}Hz, "
                f"channels={self.config.channels}, "
                f"chunk={self.config.chunk_size})"
            )

            return True

        except Exception as e:
            logger.error(f"❌ Erreur initialisation capture audio: {e}")
            return False

    def start(self):
        """Démarre la capture audio"""
        if not self.stream:
            logger.error("❌ Stream audio non initialisé")
            return

        try:
            self.is_recording = True
            self.stream.start_stream()

            # Démarrer le thread de traitement
            self.capture_thread = threading.Thread(target=self._process_audio_queue)
            self.capture_thread.daemon = True
            self.capture_thread.start()

            logger.info("▶️  Capture audio démarrée")

        except Exception as e:
            logger.error(f"❌ Erreur démarrage capture: {e}")
            self.is_recording = False

    def stop(self):
        """Arrête la capture audio"""
        if self.stream and self.stream.is_active():
            self.is_recording = False

            # Arrêter le stream
            self.stream.stop_stream()

            # Attendre la fin du thread
            if self.capture_thread and self.capture_thread.is_alive():
                self.capture_thread.join(timeout=2)

            logger.info("⏹️  Capture audio arrêtée")

    def close(self):
        """Ferme les ressources audio"""
        self.stop()

        if self.stream:
            self.stream.close()
            self.stream = None

        if self.audio:
            self.audio.terminate()
            self.audio = None

        logger.info("🔌 Ressources audio libérées")

    def set_callback(self, callback: Callable[[bytes], None]):
        """
        Définit la fonction callback pour traiter les chunks audio

        Args:
            callback: Fonction à appeler avec chaque chunk audio (bytes)
        """
        self.on_audio_chunk = callback

    def _audio_callback(self, in_data, frame_count, time_info, status):
        """
        Callback PyAudio appelé pour chaque chunk audio capturé

        Args:
            in_data: Données audio brutes
            frame_count: Nombre de frames
            time_info: Informations temporelles
            status: Statut du stream

        Returns:
            Tuple (None, pyaudio.paContinue)
        """
        if status:
            logger.warning(f"⚠️ Status audio: {status}")

        if self.is_recording:
            # Ajouter à la queue pour traitement asynchrone
            try:
                self.audio_queue.put_nowait(in_data)
            except queue.Full:
                logger.warning("⚠️ Queue audio pleine, chunk ignoré")

        return (None, pyaudio.paContinue)

    def _process_audio_queue(self):
        """Thread de traitement de la queue audio"""
        logger.info("🔄 Thread de traitement audio démarré")

        while self.is_recording:
            try:
                # Récupérer un chunk de la queue (timeout pour permettre l'arrêt)
                audio_chunk = self.audio_queue.get(timeout=0.1)

                # Appeler le callback si défini
                if self.on_audio_chunk:
                    try:
                        self.on_audio_chunk(audio_chunk)
                    except Exception as e:
                        logger.error(f"❌ Erreur dans callback audio: {e}")

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"❌ Erreur traitement queue audio: {e}")

        logger.info("🛑 Thread de traitement audio arrêté")

    def _list_audio_devices(self):
        """Liste les périphériques audio disponibles"""
        logger.info("📋 Périphériques audio disponibles:")

        for i in range(self.audio.get_device_count()):
            try:
                info = self.audio.get_device_info_by_index(i)
                if info.get("maxInputChannels", 0) > 0:
                    logger.info(
                        f"  [{i}] {info.get('name')} "
                        f"(channels={info.get('maxInputChannels')}, "
                        f"rate={info.get('defaultSampleRate')}Hz)"
                    )
            except Exception as e:
                logger.debug(f"Erreur lecture device {i}: {e}")

    def get_default_input_device(self) -> Optional[dict]:
        """
        Récupère les informations du périphérique d'entrée par défaut

        Returns:
            Dictionnaire avec les infos du device ou None
        """
        try:
            default_device_index = self.audio.get_default_input_device_info()["index"]
            return self.audio.get_device_info_by_index(default_device_index)
        except Exception as e:
            logger.error(f"❌ Erreur récupération device par défaut: {e}")
            return None
