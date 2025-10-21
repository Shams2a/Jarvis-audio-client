"""
Routes WebSocket pour le pairing
"""
import asyncio
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from ..services.pairing_websocket import pairing_notification_manager

router = APIRouter(prefix="/ws/pairing", tags=["pairing-websocket"])
logger = logging.getLogger(__name__)


@router.websocket("/{device_id}")
async def pairing_websocket(device_id: str, websocket: WebSocket):
    """
    WebSocket pour notifications de pairing en temps réel

    Remplace le polling HTTP par des notifications push.

    Flow:
    1. Client se connecte avec son device_id
    2. Client demande un code PIN via REST API
    3. Client attend ici les notifications
    4. Quand l'utilisateur confirme le pairing dans l'interface web,
       le serveur envoie une notification avec le device_token
    5. Client reçoit le token et ferme la connexion

    Messages envoyés par le serveur:
    - ping: Heartbeat pour maintenir la connexion
    - pairing_confirmed: Pairing validé (contient le device_token)
    - pairing_expired: Code PIN expiré

    Messages reçus du client:
    - pong: Réponse au ping

    Example (Python client):
    ```python
    import asyncio
    import websockets
    import json

    async def wait_for_pairing(device_id):
        uri = f"ws://localhost:8000/ws/pairing/{device_id}"

        async with websockets.connect(uri) as ws:
            while True:
                message = await ws.recv()
                data = json.loads(message)

                if data["type"] == "ping":
                    await ws.send(json.dumps({"type": "pong"}))

                elif data["type"] == "pairing_confirmed":
                    token = data["data"]["device_token"]
                    print(f"Pairing confirmé! Token: {token}")
                    return token

                elif data["type"] == "pairing_expired":
                    print("Code PIN expiré")
                    return None
    ```
    """
    # Enregistrer la connexion
    await pairing_notification_manager.connect(device_id, websocket)

    # Envoyer confirmation de connexion
    await websocket.send_json({
        "type": "connected",
        "data": {
            "device_id": device_id,
            "message": "Connexion WebSocket établie, en attente du pairing..."
        }
    })

    try:
        # Heartbeat task
        async def heartbeat():
            """Envoie des pings périodiques"""
            while True:
                try:
                    await asyncio.sleep(30)  # Ping toutes les 30s
                    await pairing_notification_manager.send_heartbeat(device_id)
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error(f"Erreur heartbeat: {e}")
                    break

        heartbeat_task = asyncio.create_task(heartbeat())

        # Boucle de réception des messages
        while True:
            data = await websocket.receive_text()
            message = None

            try:
                import json
                message = json.loads(data)
            except json.JSONDecodeError:
                logger.warning(f"Message JSON invalide reçu: {data}")
                continue

            msg_type = message.get("type")

            # Traiter les pongs
            if msg_type == "pong":
                # Client est vivant
                pass

            # Autres messages du client (pour extensions futures)
            else:
                logger.debug(f"Message reçu du client: {msg_type}")

    except WebSocketDisconnect:
        logger.info(f"Client déconnecté: {device_id}")

    except Exception as e:
        logger.error(f"Erreur WebSocket pairing: {e}")

    finally:
        # Annuler le heartbeat
        if 'heartbeat_task' in locals():
            heartbeat_task.cancel()

        # Déconnecter
        await pairing_notification_manager.disconnect(device_id, websocket)


@router.get("/stats")
async def get_pairing_ws_stats():
    """
    Retourne les statistiques des connexions WebSocket de pairing

    Utile pour le monitoring
    """
    return pairing_notification_manager.get_stats()
