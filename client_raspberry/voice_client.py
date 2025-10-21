"""
Client WebSocket pour communication audio avec Jarvis
"""
import asyncio
import json
import base64
import logging
import websockets
from typing import Optional, Callable

from .config import ClientConfig

logger = logging.getLogger(__name__)


class VoiceClient:
    """Client WebSocket pour streaming audio bidirectionnel avec Jarvis"""

    def __init__(self, config: ClientConfig):
        self.config = config
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self.is_connected = False
        self.is_running = False

        # Callbacks
        self.on_tts_audio: Optional[Callable[[str, int], None]] = None
        self.on_stt_result: Optional[Callable[[str], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
        self.on_audio_broadcast: Optional[Callable[[dict], None]] = None

    async def connect(self) -> bool:
        """
        Se connecte au WebSocket du service-voice

        Returns:
            True si connexion réussie, False sinon
        """
        try:
            logger.info(f"🔌 Connexion à {self.config.voice_ws_url}...")

            self.ws = await websockets.connect(
                self.config.voice_ws_url,
                ping_interval=20,
                ping_timeout=10
            )

            self.is_connected = True
            logger.info("✅ Connexion WebSocket établie")

            return True

        except Exception as e:
            logger.error(f"❌ Erreur connexion WebSocket: {e}")
            self.is_connected = False
            return False

    async def disconnect(self):
        """Déconnecte le WebSocket"""
        if self.ws:
            await self.ws.close()
            self.is_connected = False
            logger.info("🔌 Déconnexion WebSocket")

    async def send_audio_chunk(self, audio_chunk: bytes, codec: str = "pcm16"):
        """
        Envoie un chunk audio pour STT

        Args:
            audio_chunk: Données audio (PCM16 ou Opus)
            codec: Codec utilisé ("pcm16" ou "opus")
        """
        if not self.is_connected or not self.ws:
            logger.warning("⚠️ WebSocket non connecté")
            return

        try:
            # Encoder en base64
            audio_b64 = base64.b64encode(audio_chunk).decode('utf-8')

            # Envoyer message STT avec info codec
            message = {
                "type": "stt",
                "data": {
                    "audio_chunk": audio_b64,
                    "language": "fr",
                    "codec": codec  # Indiquer le codec au serveur
                }
            }

            await self.ws.send(json.dumps(message))

        except Exception as e:
            logger.error(f"❌ Erreur envoi audio: {e}")

    async def send_audio_end(self, audio_data: Optional[bytes] = None):
        """
        Signale la fin de l'audio pour traitement STT complet

        Args:
            audio_data: Audio complet (optionnel si déjà envoyé par chunks)
        """
        if not self.is_connected or not self.ws:
            return

        try:
            message = {
                "type": "stt_end",
                "data": {
                    "language": "fr"
                }
            }

            # Si audio fourni, l'ajouter au message
            if audio_data:
                audio_b64 = base64.b64encode(audio_data).decode('utf-8')
                message["data"]["audio_chunk"] = audio_b64

            await self.ws.send(json.dumps(message))
            logger.debug("📤 Signal fin audio envoyé")

        except Exception as e:
            logger.error(f"❌ Erreur envoi fin audio: {e}")

    async def request_tts(self, text: str, voice: Optional[str] = None, speed: float = 1.0):
        """
        Demande la synthèse TTS d'un texte

        Args:
            text: Texte à synthétiser
            voice: Voix à utiliser (optionnel)
            speed: Vitesse de lecture (1.0 = normal)
        """
        if not self.is_connected or not self.ws:
            logger.warning("⚠️ WebSocket non connecté")
            return

        try:
            message = {
                "type": "tts",
                "data": {
                    "text": text,
                    "speed": speed
                }
            }

            if voice:
                message["data"]["voice"] = voice

            await self.ws.send(json.dumps(message))
            logger.debug(f"📤 Requête TTS envoyée: {text[:50]}...")

        except Exception as e:
            logger.error(f"❌ Erreur requête TTS: {e}")

    async def send_ping(self):
        """Envoie un ping pour keep-alive"""
        if not self.is_connected or not self.ws:
            return

        try:
            await self.ws.send(json.dumps({"type": "ping"}))
        except Exception as e:
            logger.debug(f"Erreur envoi ping: {e}")

    async def listen(self):
        """
        Écoute les messages du serveur

        Doit être exécuté dans une task asyncio séparée
        """
        if not self.ws:
            logger.error("❌ WebSocket non initialisé")
            return

        logger.info("👂 Écoute des messages serveur...")
        self.is_running = True

        try:
            async for message in self.ws:
                try:
                    data = json.loads(message)
                    await self._handle_message(data)

                except json.JSONDecodeError as e:
                    logger.error(f"❌ Erreur décodage JSON: {e}")
                except Exception as e:
                    logger.error(f"❌ Erreur traitement message: {e}")

        except websockets.exceptions.ConnectionClosed:
            logger.warning("⚠️ Connexion WebSocket fermée")
            self.is_connected = False
        except Exception as e:
            logger.error(f"❌ Erreur écoute WebSocket: {e}")
            self.is_connected = False
        finally:
            self.is_running = False

    async def _handle_message(self, message: dict):
        """
        Traite un message reçu du serveur

        Args:
            message: Message JSON décodé
        """
        msg_type = message.get("type")
        msg_data = message.get("data", {})

        if msg_type == "ping":
            # Répondre au ping
            await self.ws.send(json.dumps({"type": "pong"}))

        elif msg_type == "pong":
            # Pong reçu
            pass

        elif msg_type == "stt_result":
            # Résultat STT
            text = msg_data.get("text", "")
            logger.info(f"📝 Transcription reçue: {text}")

            if self.on_stt_result:
                self.on_stt_result(text)

        elif msg_type == "tts_result":
            # Résultat TTS (audio)
            audio_base64 = msg_data.get("audio_base64")
            sample_rate = msg_data.get("sample_rate", self.config.sample_rate)
            duration = msg_data.get("duration_seconds", 0)

            logger.info(f"🔊 Audio TTS reçu (durée: {duration:.2f}s, rate: {sample_rate}Hz)")

            if self.on_tts_audio and audio_base64:
                self.on_tts_audio(audio_base64, sample_rate)

        elif msg_type == "audio_broadcast":
            # Broadcast multi-room
            logger.info("📢 Broadcast audio multi-room reçu")

            if self.on_audio_broadcast:
                self.on_audio_broadcast(message)

        elif msg_type == "error":
            # Erreur serveur
            error = message.get("error", "Erreur inconnue")
            logger.error(f"❌ Erreur serveur: {error}")

            if self.on_error:
                self.on_error(error)

        else:
            logger.warning(f"⚠️ Type de message inconnu: {msg_type}")

    def set_tts_callback(self, callback: Callable[[str, int], None]):
        """
        Définit le callback pour recevoir l'audio TTS

        Args:
            callback: Fonction callback(audio_base64: str, sample_rate: int)
        """
        self.on_tts_audio = callback

    def set_stt_callback(self, callback: Callable[[str], None]):
        """
        Définit le callback pour recevoir les résultats STT

        Args:
            callback: Fonction callback(text: str)
        """
        self.on_stt_result = callback

    def set_error_callback(self, callback: Callable[[str], None]):
        """
        Définit le callback pour les erreurs

        Args:
            callback: Fonction callback(error: str)
        """
        self.on_error = callback

    def set_broadcast_callback(self, callback: Callable[[dict], None]):
        """
        Définit le callback pour les broadcasts multi-room

        Args:
            callback: Fonction callback(message: dict)
        """
        self.on_audio_broadcast = callback

    async def run(self):
        """
        Boucle principale du client (connexion + écoute)

        Reconnecte automatiquement en cas de déconnexion
        """
        retry_delay = 5

        while True:
            try:
                # Connexion
                if not self.is_connected:
                    connected = await self.connect()

                    if not connected:
                        logger.warning(f"⏳ Nouvelle tentative dans {retry_delay}s...")
                        await asyncio.sleep(retry_delay)
                        continue

                # Écoute
                await self.listen()

            except Exception as e:
                logger.error(f"❌ Erreur client: {e}")

            # Attendre avant reconnexion
            logger.info(f"🔄 Reconnexion dans {retry_delay}s...")
            await asyncio.sleep(retry_delay)
