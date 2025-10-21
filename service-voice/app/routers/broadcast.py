"""
Routes pour le broadcast vocal (diffusion de messages vocaux)
"""
from fastapi import APIRouter, HTTPException
import uuid
import time

from ..models import (
    StandardResponse,
    BroadcastSpeakRequest,
    BroadcastSpeakResponse
)
from ..utils.jarvis_voice_manager import jarvis_voice
from ..logger import logger

router = APIRouter(prefix="/voice/broadcast", tags=["Broadcast"])


# ==========================================
# Gestionnaire des connexions WebSocket
# ==========================================

class BroadcastManager:
    """
    Gestionnaire des connexions WebSocket pour le broadcast vocal

    Maintient une liste de connexions par utilisateur/profil
    et permet de diffuser des messages vocaux
    """

    def __init__(self):
        # Structure: {(user_id, profile_id): [websocket1, websocket2, ...]}
        self.connections: dict = {}

    def add_connection(self, user_id: int, profile_id: int, websocket):
        """Ajoute une connexion WebSocket pour un utilisateur"""
        key = (user_id, profile_id)
        if key not in self.connections:
            self.connections[key] = []
        self.connections[key].append(websocket)
        logger.info(f"Connexion WebSocket ajoutée pour user_id={user_id}, profile_id={profile_id}")

    def remove_connection(self, user_id: int, profile_id: int, websocket):
        """Retire une connexion WebSocket"""
        key = (user_id, profile_id)
        if key in self.connections:
            try:
                self.connections[key].remove(websocket)
                if not self.connections[key]:
                    del self.connections[key]
                logger.info(f"Connexion WebSocket retirée pour user_id={user_id}, profile_id={profile_id}")
            except ValueError:
                pass

    async def broadcast_to_user(self, user_id: int, profile_id: int, message: dict) -> int:
        """
        Diffuse un message vocal à toutes les connexions d'un utilisateur

        Returns:
            Nombre de connexions qui ont reçu le message
        """
        key = (user_id, profile_id)
        connections = self.connections.get(key, [])

        sent_count = 0
        dead_connections = []

        for websocket in connections:
            try:
                await websocket.send_json(message)
                sent_count += 1
            except Exception as e:
                logger.warning(f"Erreur envoi WebSocket: {e}")
                dead_connections.append(websocket)

        # Nettoyer les connexions mortes
        for dead_ws in dead_connections:
            self.remove_connection(user_id, profile_id, dead_ws)

        return sent_count

    def get_connection_count(self, user_id: int = None, profile_id: int = None) -> int:
        """Retourne le nombre de connexions actives"""
        if user_id and profile_id:
            key = (user_id, profile_id)
            return len(self.connections.get(key, []))
        else:
            return sum(len(conns) for conns in self.connections.values())


# Instance globale du gestionnaire
broadcast_manager = BroadcastManager()


# ==========================================
# Endpoint de broadcast vocal
# ==========================================

@router.post("/speak", response_model=StandardResponse[BroadcastSpeakResponse])
async def broadcast_speak(request: BroadcastSpeakRequest):
    """
    Synthétise un message vocal et le diffuse via WebSocket

    Ce endpoint est conçu pour être appelé par d'autres services
    (comme service-memory pour les messages proactifs).

    Flow:
    1. Reçoit le texte + cible (user_id, profile_id)
    2. Génère l'audio TTS avec la voix de Jarvis
    3. Diffuse l'audio via WebSocket à toutes les connexions de l'utilisateur
    4. Retourne l'audio encodé en base64 (pour backup/log)

    Args:
        request: Requête avec texte, user_id, profile_id, importance, etc.

    Returns:
        Audio généré + confirmation de diffusion

    Example:
        ```bash
        curl -X POST "http://localhost:8007/voice/broadcast/speak" \\
          -H "Content-Type: application/json" \\
          -d '{
            "text": "Rappel: Vous avez un rendez-vous dans 15 minutes",
            "user_id": 2,
            "profile_id": 2,
            "importance": "high",
            "speed": 1.0
          }'
        ```
    """
    try:
        start_time = time.time()
        broadcast_id = str(uuid.uuid4())

        logger.info(
            f"Broadcast vocal demandé",
            broadcast_id=broadcast_id,
            user_id=request.user_id,
            profile_id=request.profile_id,
            text_length=len(request.text),
            importance=request.importance
        )

        # 1. Générer l'audio avec la voix de Jarvis
        # Ajuster la vitesse selon l'importance
        speed = request.speed
        if request.importance == "urgent":
            speed = min(speed * 1.2, 2.0)  # Accélérer pour messages urgents

        tts_result = await jarvis_voice.speak(
            text=request.text,
            speed_override=speed if speed != 1.0 else None,
            output_format="wav"
        )

        # 2. Préparer le message WebSocket
        ws_message = {
            "type": "voice_broadcast",
            "data": {
                "broadcast_id": broadcast_id,
                "text": request.text,
                "audio_base64": tts_result["audio_base64"],
                "duration_seconds": tts_result["duration_seconds"],
                "sample_rate": tts_result["sample_rate"],
                "importance": request.importance,
                "timestamp": time.time()
            }
        }

        # 3. Diffuser aux cibles
        targets_sent = []

        # Déterminer les cibles
        target_list = request.targets or ["frontend"]  # Par défaut: frontend seulement

        if "all" in target_list:
            target_list = ["frontend", "devices"]

        # Diffuser au frontend
        if "frontend" in target_list:
            sent_count = await broadcast_manager.broadcast_to_user(
                request.user_id,
                request.profile_id,
                ws_message
            )

            if sent_count > 0:
                targets_sent.append("frontend")
                logger.info(f"Audio diffusé à {sent_count} connexion(s) frontend")
            else:
                logger.warning(
                    f"Aucune connexion frontend active pour user_id={request.user_id}, profile_id={request.profile_id}"
                )

        # TODO: Diffuser aux devices (Raspberry Pi, enceintes connectées, etc.)
        # if "devices" in target_list:
        #     await broadcast_to_devices(request.user_id, ws_message)
        #     targets_sent.append("devices")

        # Calculer temps total
        processing_time = (time.time() - start_time) * 1000

        # Construire la réponse
        response_data = BroadcastSpeakResponse(
            broadcast_id=broadcast_id,
            text=request.text,
            audio_base64=tts_result["audio_base64"],
            duration_seconds=tts_result["duration_seconds"],
            targets_sent=targets_sent,
            processing_time_ms=processing_time
        )

        logger.info(
            f"✅ Broadcast vocal réussi",
            broadcast_id=broadcast_id,
            targets=targets_sent,
            processing_time_ms=f"{processing_time:.0f}ms"
        )

        return StandardResponse.success(response_data)

    except Exception as e:
        logger.error(f"❌ Erreur broadcast vocal: {str(e)}", exc_info=True)
        return StandardResponse.failure(f"Erreur broadcast: {str(e)}")


@router.get("/connections/count")
async def get_connection_count(user_id: int = None, profile_id: int = None):
    """
    Retourne le nombre de connexions WebSocket actives

    Args:
        user_id: Filtrer par user_id (optionnel)
        profile_id: Filtrer par profile_id (optionnel)

    Returns:
        Nombre de connexions actives
    """
    try:
        if user_id and profile_id:
            count = broadcast_manager.get_connection_count(user_id, profile_id)
            return StandardResponse.success({
                "user_id": user_id,
                "profile_id": profile_id,
                "connection_count": count
            })
        else:
            total_count = broadcast_manager.get_connection_count()
            return StandardResponse.success({
                "total_connections": total_count,
                "unique_users": len(broadcast_manager.connections)
            })

    except Exception as e:
        logger.error(f"Erreur récupération connexions: {e}")
        return StandardResponse.failure(str(e))
