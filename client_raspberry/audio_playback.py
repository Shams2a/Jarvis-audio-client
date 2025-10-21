"""
Module de lecture audio (TTS)
"""
import pyaudio
import logging
import base64
import threading
import queue
from typing import Optional

from .config import ClientConfig

logger = logging.getLogger(__name__)


class AudioPlayback:
    """Gestionnaire de lecture audio pour TTS"""

    def __init__(self, config: ClientConfig):
        self.config = config
        self.audio = None
        self.stream = None
        self.playback_queue = queue.Queue()
        self.playback_thread: Optional[threading.Thread] = None
        self.is_playing = False
        self.stop_playback = False

    def initialize(self) -> bool:
        """
        Initialise PyAudio pour la lecture

        Returns:
            True si succès, False sinon
        """
        try:
            self.audio = pyaudio.PyAudio()

            logger.info("🔊 Playback audio initialisé")
            return True

        except Exception as e:
            logger.error(f"❌ Erreur initialisation playback: {e}")
            return False

    def start(self):
        """Démarre le thread de playback"""
        if self.playback_thread and self.playback_thread.is_alive():
            logger.warning("⚠️ Thread de playback déjà actif")
            return

        self.stop_playback = False
        self.playback_thread = threading.Thread(target=self._playback_worker)
        self.playback_thread.daemon = True
        self.playback_thread.start()

        logger.info("▶️  Playback thread démarré")

    def stop(self):
        """Arrête le playback"""
        self.stop_playback = True

        if self.playback_thread and self.playback_thread.is_alive():
            self.playback_thread.join(timeout=2)

        logger.info("⏹️  Playback arrêté")

    def close(self):
        """Ferme les ressources audio"""
        self.stop()

        if self.stream:
            self.stream.close()
            self.stream = None

        if self.audio:
            self.audio.terminate()
            self.audio = None

        logger.info("🔌 Ressources playback libérées")

    def play_audio(self, audio_data: bytes, sample_rate: Optional[int] = None):
        """
        Joue un chunk audio

        Args:
            audio_data: Données audio brutes (PCM16)
            sample_rate: Taux d'échantillonnage (utilise config par défaut si None)
        """
        if sample_rate is None:
            sample_rate = self.config.sample_rate

        # Ajouter à la queue de playback
        self.playback_queue.put((audio_data, sample_rate))

    def play_audio_base64(self, audio_base64: str, sample_rate: Optional[int] = None):
        """
        Joue un audio encodé en base64

        Args:
            audio_base64: Audio encodé en base64
            sample_rate: Taux d'échantillonnage
        """
        try:
            audio_data = base64.b64decode(audio_base64)
            self.play_audio(audio_data, sample_rate)
        except Exception as e:
            logger.error(f"❌ Erreur décodage audio base64: {e}")

    def _playback_worker(self):
        """Thread worker pour la lecture audio"""
        logger.info("🔄 Thread playback worker démarré")

        while not self.stop_playback:
            try:
                # Récupérer audio de la queue (timeout pour permettre l'arrêt)
                audio_data, sample_rate = self.playback_queue.get(timeout=0.5)

                # Jouer l'audio
                self._play_audio_sync(audio_data, sample_rate)

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"❌ Erreur playback worker: {e}")

        logger.info("🛑 Thread playback worker arrêté")

    def _play_audio_sync(self, audio_data: bytes, sample_rate: int):
        """
        Joue l'audio de manière synchrone

        Args:
            audio_data: Données audio PCM16
            sample_rate: Taux d'échantillonnage
        """
        stream = None

        try:
            self.is_playing = True

            # Ouvrir un stream temporaire pour cette lecture
            stream = self.audio.open(
                format=pyaudio.paInt16,
                channels=self.config.channels,
                rate=sample_rate,
                output=True
            )

            # Jouer l'audio par chunks
            chunk_size = 1024
            for i in range(0, len(audio_data), chunk_size):
                if self.stop_playback:
                    break
                chunk = audio_data[i:i + chunk_size]
                stream.write(chunk)

            logger.debug(f"🔊 Audio joué ({len(audio_data)} bytes, {sample_rate}Hz)")

        except Exception as e:
            logger.error(f"❌ Erreur lecture audio: {e}")

        finally:
            self.is_playing = False
            if stream:
                stream.stop_stream()
                stream.close()

    def clear_queue(self):
        """Vide la queue de playback"""
        while not self.playback_queue.empty():
            try:
                self.playback_queue.get_nowait()
            except queue.Empty:
                break

        logger.info("🗑️  Queue playback vidée")

    def _list_audio_devices(self):
        """Liste les périphériques audio de sortie disponibles"""
        logger.info("📋 Périphériques audio de sortie disponibles:")

        for i in range(self.audio.get_device_count()):
            try:
                info = self.audio.get_device_info_by_index(i)
                if info.get("maxOutputChannels", 0) > 0:
                    logger.info(
                        f"  [{i}] {info.get('name')} "
                        f"(channels={info.get('maxOutputChannels')}, "
                        f"rate={info.get('defaultSampleRate')}Hz)"
                    )
            except Exception as e:
                logger.debug(f"Erreur lecture device {i}: {e}")
