"""
WebSocket pour streaming audio temps réel
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from typing import Dict, Set
import json
import base64
import asyncio

# STT temporairement désactivé (problème PyAV/faster-whisper)
# from ..utils.stt_engine import stt_engine
from ..utils.tts_engine import tts_engine
from ..logger import logger
from ..config import settings

router = APIRouter(prefix="/ws", tags=["WebSocket"])

# Gestion des connexions actives
active_connections: Dict[str, WebSocket] = {}
audio_buffers: Dict[str, list] = {}


class ConnectionManager:
    """Gestionnaire de connexions WebSocket"""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket, client_id: str):
        """Accepte une nouvelle connexion"""
        await websocket.accept()
        self.active_connections.add(websocket)
        active_connections[client_id] = websocket
        audio_buffers[client_id] = []

        logger.info(f"✅ WebSocket connecté: {client_id}", total_connections=len(self.active_connections))

    def disconnect(self, websocket: WebSocket, client_id: str):
        """Déconnecte un client"""
        self.active_connections.discard(websocket)
        active_connections.pop(client_id, None)
        audio_buffers.pop(client_id, None)

        logger.info(f"❌ WebSocket déconnecté: {client_id}", total_connections=len(self.active_connections))

    async def send_message(self, websocket: WebSocket, message: dict):
        """Envoie un message à un client"""
        await websocket.send_text(json.dumps(message))

    async def broadcast(self, message: dict):
        """Broadcast à tous les clients"""
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except:
                pass


manager = ConnectionManager()


@router.websocket("/voice")
async def websocket_voice_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint pour streaming bidirectionnel STT + TTS

    Protocol:
    - Client → Server: Audio chunks (base64) pour STT
    - Server → Client: Transcription partielle + audio TTS

    Message format:
    {
        "type": "stt" | "tts" | "ping" | "pong",
        "data": {
            "audio_chunk": "base64..." (pour STT),
            "text": "transcription..." (résultat STT),
            "audio": "base64..." (résultat TTS)
        }
    }

    Example usage (JavaScript):
    ```javascript
    const ws = new WebSocket('ws://localhost:8010/ws/voice');

    // Envoyer audio pour STT
    ws.send(JSON.stringify({
        type: 'stt',
        data: { audio_chunk: audioBase64, language: 'fr' }
    }));

    // Recevoir transcription
    ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        if (msg.type === 'stt_result') {
            console.log('Transcription:', msg.data.text);
        }
    };
    ```
    """
    client_id = id(websocket)

    await manager.connect(websocket, str(client_id))

    try:
        # Heartbeat task
        async def heartbeat():
            while True:
                try:
                    await websocket.send_text(json.dumps({"type": "ping"}))
                    await asyncio.sleep(settings.WS_HEARTBEAT_INTERVAL)
                except:
                    break

        heartbeat_task = asyncio.create_task(heartbeat())

        while True:
            # Recevoir message
            data = await websocket.receive_text()
            message = json.loads(data)

            msg_type = message.get("type")
            msg_data = message.get("data", {})

            # Traiter selon le type
            if msg_type == "stt":
                # Streaming STT
                await handle_stt_message(websocket, str(client_id), msg_data)

            elif msg_type == "stt_end":
                # Fin de l'audio, traiter buffer complet
                await process_stt_buffer(websocket, str(client_id), msg_data)

            elif msg_type == "tts":
                # Synthèse TTS
                await handle_tts_message(websocket, str(client_id), msg_data)

            elif msg_type == "pong":
                # Pong reçu
                pass

            else:
                await manager.send_message(websocket, {
                    "type": "error",
                    "error": f"Type de message inconnu: {msg_type}"
                })

    except WebSocketDisconnect:
        manager.disconnect(websocket, str(client_id))
        heartbeat_task.cancel()

    except Exception as e:
        logger.error(f"Erreur WebSocket: {str(e)}")
        manager.disconnect(websocket, str(client_id))
        heartbeat_task.cancel()


async def handle_stt_message(websocket: WebSocket, client_id: str, data: dict):
    """
    Traite un message STT (chunk audio)

    Accumule les chunks dans un buffer pour transcription finale
    """
    try:
        audio_chunk_b64 = data.get("audio_chunk")
        language = data.get("language", "fr")

        if not audio_chunk_b64:
            return

        # Décoder audio
        audio_chunk = base64.b64decode(audio_chunk_b64)

        # Ajouter au buffer
        if client_id not in audio_buffers:
            audio_buffers[client_id] = []

        audio_buffers[client_id].append(audio_chunk)

        # Optionnel: transcription partielle si buffer > seuil
        buffer_size = sum(len(chunk) for chunk in audio_buffers[client_id])

        if buffer_size > 1024 * 100:  # 100KB = ~3-4s d'audio
            # STT temporairement désactivé
            await manager.send_message(websocket, {
                "type": "error",
                "error": "STT temporairement désactivé (problème PyAV/faster-whisper)"
            })
            audio_buffers[client_id] = []

    except Exception as e:
        logger.error(f"Erreur traitement STT: {str(e)}")
        await manager.send_message(websocket, {
            "type": "error",
            "error": f"Erreur STT: {str(e)}"
        })


async def process_stt_buffer(websocket: WebSocket, client_id: str, data: dict):
    """
    Traite le buffer STT complet (fin de l'enregistrement)
    """
    try:
        language = data.get("language", "fr")
        audio_chunk_b64 = data.get("audio_chunk")

        # Si audio fourni directement dans le message stt_end
        if audio_chunk_b64:
            audio_chunk = base64.b64decode(audio_chunk_b64)
            full_audio = audio_chunk
        # Sinon utiliser le buffer accumulé
        elif client_id in audio_buffers and audio_buffers[client_id]:
            full_audio = b''.join(audio_buffers[client_id])
        else:
            await manager.send_message(websocket, {
                "type": "error",
                "error": "Aucun audio reçu"
            })
            return

        # STT temporairement désactivé
        await manager.send_message(websocket, {
            "type": "error",
            "error": "STT temporairement désactivé (problème PyAV/faster-whisper)"
        })

        # Vider buffer
        audio_buffers[client_id] = []

    except Exception as e:
        logger.error(f"Erreur traitement buffer STT: {str(e)}")
        await manager.send_message(websocket, {
            "type": "error",
            "error": f"Erreur: {str(e)}"
        })


async def handle_tts_message(websocket: WebSocket, client_id: str, data: dict):
    """
    Traite un message TTS (synthèse texte → audio)
    """
    try:
        text = data.get("text")
        voice = data.get("voice")
        speed = data.get("speed", 1.0)

        if not text:
            await manager.send_message(websocket, {
                "type": "error",
                "error": "Texte vide"
            })
            return

        # Synthèse TTS
        result = await tts_engine.synthesize(
            text=text,
            voice=voice,
            speed=speed
        )

        # Envoyer audio
        await manager.send_message(websocket, {
            "type": "tts_result",
            "data": {
                "audio_base64": result["audio_base64"],
                "duration_seconds": result["duration_seconds"],
                "sample_rate": result["sample_rate"],
                "processing_time_ms": result["processing_time_ms"]
            }
        })

    except Exception as e:
        logger.error(f"Erreur traitement TTS: {str(e)}")
        await manager.send_message(websocket, {
            "type": "error",
            "error": f"Erreur TTS: {str(e)}"
        })


@router.websocket("/voice/stt")
async def websocket_stt_only(websocket: WebSocket):
    """
    WebSocket dédié uniquement à STT

    Plus simple si besoin uniquement de transcription
    """
    client_id = str(id(websocket))
    await manager.connect(websocket, client_id)

    try:
        # STT temporairement désactivé
        await websocket.send_json({
            "error": "STT temporairement désactivé (problème PyAV/faster-whisper)"
        })
        await websocket.close()

    except WebSocketDisconnect:
        manager.disconnect(websocket, client_id)


@router.websocket("/voice/tts")
async def websocket_tts_only(websocket: WebSocket):
    """
    WebSocket dédié uniquement à TTS

    Plus simple si besoin uniquement de synthèse
    """
    client_id = str(id(websocket))
    await manager.connect(websocket, client_id)

    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            text = message.get("text", "")
            speed = message.get("speed", 1.0)

            # Synthèse
            result = await tts_engine.synthesize(
                text=text,
                speed=speed
            )

            # Envoyer audio
            await websocket.send_json({
                "audio_base64": result["audio_base64"],
                "duration_seconds": result["duration_seconds"],
                "sample_rate": result["sample_rate"]
            })

    except WebSocketDisconnect:
        manager.disconnect(websocket, client_id)


@router.websocket("/voice-broadcast")
async def websocket_voice_broadcast(
    websocket: WebSocket,
    user_id: int = Query(...),
    profile_id: int = Query(...)
):
    """
    WebSocket pour recevoir les broadcasts vocaux (messages proactifs avec voix)

    Le frontend se connecte à ce WebSocket pour recevoir les messages vocaux
    diffusés par le service-voice (via /voice/broadcast/speak)

    Args:
        websocket: Connexion WebSocket
        user_id: ID utilisateur
        profile_id: ID profil

    Flow:
    1. Frontend se connecte avec user_id et profile_id
    2. Connexion enregistrée dans broadcast_manager
    3. Quand service-memory envoie un message proactif, il appelle /voice/broadcast/speak
    4. /voice/broadcast/speak génère l'audio et l'envoie via ce WebSocket
    5. Frontend reçoit l'audio et le joue

    Example:
        ```javascript
        const ws = new WebSocket('ws://localhost:8007/ws/voice-broadcast?user_id=2&profile_id=2');
        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.type === 'voice_broadcast') {
                const audio = new Audio(`data:audio/wav;base64,${data.data.audio_base64}`);
                audio.play();
            }
        };
        ```
    """
    # Importer le broadcast_manager ici pour éviter circular import
    from .broadcast import broadcast_manager

    await websocket.accept()

    # Enregistrer la connexion
    broadcast_manager.add_connection(user_id, profile_id, websocket)

    logger.info(
        f"📡 Connexion broadcast vocal établie",
        user_id=user_id,
        profile_id=profile_id,
        total_connections=broadcast_manager.get_connection_count()
    )

    try:
        # Envoyer un message de confirmation
        await websocket.send_json({
            "type": "connected",
            "data": {
                "user_id": user_id,
                "profile_id": profile_id,
                "message": "Connexion broadcast vocal établie"
            }
        })

        # Boucle pour maintenir la connexion ouverte
        while True:
            # Recevoir des messages (ping/pong pour keep-alive)
            data = await websocket.receive_text()
            message = json.loads(data)

            # Traiter ping pour keep-alive
            if message.get("type") == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        broadcast_manager.remove_connection(user_id, profile_id, websocket)
        logger.info(f"❌ Déconnexion broadcast vocal user_id={user_id}, profile_id={profile_id}")
    except Exception as e:
        logger.error(f"Erreur WebSocket broadcast: {e}")
        broadcast_manager.remove_connection(user_id, profile_id, websocket)
