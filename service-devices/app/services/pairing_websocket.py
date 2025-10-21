"""
Service WebSocket pour notifications de pairing en temps réel
"""
import asyncio
import logging
from typing import Dict, Set
from fastapi import WebSocket
from datetime import datetime

logger = logging.getLogger(__name__)


class PairingNotificationManager:
    """Gestionnaire de notifications WebSocket pour le pairing"""

    def __init__(self):
        # Stockage des connexions WebSocket par device_id
        self.connections: Dict[str, Set[WebSocket]] = {}
        self.lock = asyncio.Lock()

    async def connect(self, device_id: str, websocket: WebSocket):
        """
        Enregistre une nouvelle connexion WebSocket

        Args:
            device_id: ID de l'appareil
            websocket: Connexion WebSocket
        """
        await websocket.accept()

        async with self.lock:
            if device_id not in self.connections:
                self.connections[device_id] = set()

            self.connections[device_id].add(websocket)

        logger.info(f"📡 WebSocket pairing connecté pour device {device_id}")
        logger.debug(f"   Total connexions: {sum(len(conns) for conns in self.connections.values())}")

    async def disconnect(self, device_id: str, websocket: WebSocket):
        """
        Déconnecte un WebSocket

        Args:
            device_id: ID de l'appareil
            websocket: Connexion WebSocket
        """
        async with self.lock:
            if device_id in self.connections:
                self.connections[device_id].discard(websocket)

                # Supprimer l'entrée si plus aucune connexion
                if not self.connections[device_id]:
                    del self.connections[device_id]

        logger.info(f"📡 WebSocket pairing déconnecté pour device {device_id}")

    async def notify_pairing_success(
        self,
        device_id: str,
        device_token: str,
        user_id: int,
        profile_id: int
    ):
        """
        Notifie le client que le pairing a été confirmé

        Args:
            device_id: ID de l'appareil
            device_token: Token JWT généré
            user_id: ID de l'utilisateur
            profile_id: ID du profil
        """
        async with self.lock:
            if device_id not in self.connections:
                logger.debug(f"Aucune connexion WebSocket pour device {device_id}")
                return

            connections = list(self.connections[device_id])

        message = {
            "type": "pairing_confirmed",
            "data": {
                "device_id": device_id,
                "device_token": device_token,
                "user_id": user_id,
                "profile_id": profile_id,
                "timestamp": datetime.utcnow().isoformat()
            }
        }

        # Envoyer à toutes les connexions actives
        disconnected = []
        for websocket in connections:
            try:
                await websocket.send_json(message)
                logger.info(f"✅ Notification pairing envoyée à device {device_id}")
            except Exception as e:
                logger.error(f"❌ Erreur envoi notification: {e}")
                disconnected.append(websocket)

        # Nettoyer les connexions mortes
        if disconnected:
            async with self.lock:
                for ws in disconnected:
                    if device_id in self.connections:
                        self.connections[device_id].discard(ws)

    async def notify_pairing_expired(self, device_id: str, pin_code: str):
        """
        Notifie le client que le code PIN a expiré

        Args:
            device_id: ID de l'appareil
            pin_code: Code PIN expiré
        """
        async with self.lock:
            if device_id not in self.connections:
                return

            connections = list(self.connections[device_id])

        message = {
            "type": "pairing_expired",
            "data": {
                "device_id": device_id,
                "pin_code": pin_code,
                "timestamp": datetime.utcnow().isoformat()
            }
        }

        for websocket in connections:
            try:
                await websocket.send_json(message)
                logger.warning(f"⏰ Notification expiration PIN envoyée à device {device_id}")
            except Exception as e:
                logger.error(f"❌ Erreur envoi notification expiration: {e}")

    async def send_heartbeat(self, device_id: str):
        """
        Envoie un heartbeat pour maintenir la connexion

        Args:
            device_id: ID de l'appareil
        """
        async with self.lock:
            if device_id not in self.connections:
                return

            connections = list(self.connections[device_id])

        message = {
            "type": "ping",
            "timestamp": datetime.utcnow().isoformat()
        }

        disconnected = []
        for websocket in connections:
            try:
                await websocket.send_json(message)
            except Exception:
                disconnected.append(websocket)

        # Nettoyer
        if disconnected:
            async with self.lock:
                for ws in disconnected:
                    if device_id in self.connections:
                        self.connections[device_id].discard(ws)

    def get_stats(self) -> dict:
        """Retourne les statistiques des connexions"""
        return {
            "total_devices": len(self.connections),
            "total_connections": sum(len(conns) for conns in self.connections.values()),
            "devices": {
                device_id: len(conns)
                for device_id, conns in self.connections.items()
            }
        }


# Instance globale
pairing_notification_manager = PairingNotificationManager()
