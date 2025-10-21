"""
Gestionnaire de groupes audio multi-room
"""
import logging
import asyncio
import time
from typing import List, Optional, Dict, Set
from sqlalchemy.orm import Session
from datetime import datetime

logger = logging.getLogger(__name__)


class AudioGroupDB:
    """Modèle SQLAlchemy pour les groupes audio (à créer dans database.py)"""
    pass


class AudioGroupManager:
    """Gestionnaire de groupes audio pour multi-room"""

    # Connexions WebSocket actives par device_id
    active_device_connections: Dict[str, Set] = {}

    @staticmethod
    def create_group(
        db: Session,
        name: str,
        group_type: str,
        device_ids: List[str],
        user_id: int,
        profile_id: int,
        master_device_id: Optional[str] = None
    ) -> Optional[dict]:
        """
        Crée un nouveau groupe audio

        Args:
            db: Session DB
            name: Nom du groupe
            group_type: Type de groupe
            device_ids: Liste des device_id
            user_id: ID utilisateur
            profile_id: ID profil
            master_device_id: Device maître (optionnel)

        Returns:
            Groupe créé ou None
        """
        try:
            from ..database import DeviceDB

            # Vérifier que tous les appareils existent et appartiennent à l'utilisateur
            devices = db.query(DeviceDB).filter(
                DeviceDB.device_id.in_(device_ids),
                DeviceDB.user_id == user_id,
                DeviceDB.profile_id == profile_id,
                DeviceDB.is_paired == True
            ).all()

            if len(devices) != len(device_ids):
                logger.error("❌ Certains appareils n'existent pas ou n'appartiennent pas à l'utilisateur")
                return None

            # Vérifier que tous les appareils ont la capacité audio_output
            for device in devices:
                if "audio_output" not in device.capabilities:
                    logger.error(f"❌ Appareil {device.device_id} n'a pas la capacité audio_output")
                    return None

            # Créer le groupe (simplifié, à adapter avec votre DB)
            group_data = {
                "id": int(time.time() * 1000),  # ID temporaire
                "name": name,
                "group_type": group_type,
                "device_ids": device_ids,
                "master_device_id": master_device_id or device_ids[0],
                "sync_offset_ms": 0,
                "is_active": True,
                "user_id": user_id,
                "profile_id": profile_id,
                "created_at": datetime.utcnow()
            }

            logger.info(f"✅ Groupe audio créé: {name} ({len(device_ids)} appareils)")
            return group_data

        except Exception as e:
            logger.error(f"❌ Erreur création groupe: {e}")
            return None

    @staticmethod
    async def broadcast_audio(
        group: dict,
        audio_data: bytes,
        codec: str = "opus",
        sample_rate: int = 16000,
        sync_timestamp: Optional[float] = None
    ) -> bool:
        """
        Broadcast audio vers tous les appareils d'un groupe

        Synchronisation:
        - Si sync_timestamp fourni: tous les appareils jouent à ce timestamp
        - Sinon: timestamp calculé pour lecture dans ~100ms

        Args:
            group: Données du groupe
            audio_data: Données audio (Opus ou PCM16)
            codec: Codec utilisé
            sample_rate: Taux d'échantillonnage
            sync_timestamp: Timestamp pour synchro (optionnel)

        Returns:
            True si succès, False sinon
        """
        try:
            device_ids = group["device_ids"]

            # Calculer timestamp de synchronisation si non fourni
            if sync_timestamp is None:
                # Jouer dans 100ms (temps pour que tous reçoivent)
                sync_timestamp = time.time() + 0.1

            logger.info(
                f"📢 Broadcast audio vers groupe '{group['name']}' "
                f"({len(device_ids)} appareils, sync={sync_timestamp:.3f})"
            )

            # Préparer le message
            import base64
            audio_b64 = base64.b64encode(audio_data).decode('utf-8')

            message = {
                "type": "audio_broadcast",
                "data": {
                    "group_id": group["id"],
                    "group_name": group["name"],
                    "audio_base64": audio_b64,
                    "codec": codec,
                    "sample_rate": sample_rate,
                    "sync_timestamp": sync_timestamp,
                    "master_device_id": group.get("master_device_id")
                }
            }

            # Envoyer à tous les appareils du groupe
            tasks = []
            for device_id in device_ids:
                task = AudioGroupManager._send_to_device(device_id, message)
                tasks.append(task)

            # Exécuter en parallèle
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Compter les succès
            success_count = sum(1 for r in results if r is True)

            logger.info(
                f"✅ Broadcast envoyé à {success_count}/{len(device_ids)} appareils"
            )

            return success_count > 0

        except Exception as e:
            logger.error(f"❌ Erreur broadcast audio: {e}")
            return False

    @staticmethod
    async def _send_to_device(device_id: str, message: dict) -> bool:
        """
        Envoie un message à un appareil via WebSocket

        Args:
            device_id: ID de l'appareil
            message: Message à envoyer

        Returns:
            True si succès
        """
        try:
            # Récupérer les connexions WebSocket pour cet appareil
            connections = AudioGroupManager.active_device_connections.get(device_id, set())

            if not connections:
                logger.warning(f"⚠️ Aucune connexion WebSocket pour {device_id}")
                return False

            # Envoyer à toutes les connexions actives
            sent = False
            for ws in list(connections):
                try:
                    await ws.send_json(message)
                    sent = True
                except Exception as e:
                    logger.error(f"❌ Erreur envoi à {device_id}: {e}")
                    # Retirer la connexion morte
                    connections.discard(ws)

            return sent

        except Exception as e:
            logger.error(f"❌ Erreur _send_to_device: {e}")
            return False

    @staticmethod
    def register_device_connection(device_id: str, websocket):
        """
        Enregistre une connexion WebSocket pour un appareil

        Args:
            device_id: ID de l'appareil
            websocket: Connexion WebSocket
        """
        if device_id not in AudioGroupManager.active_device_connections:
            AudioGroupManager.active_device_connections[device_id] = set()

        AudioGroupManager.active_device_connections[device_id].add(websocket)
        logger.info(f"📡 Connexion enregistrée pour {device_id}")

    @staticmethod
    def unregister_device_connection(device_id: str, websocket):
        """
        Désenregistre une connexion WebSocket

        Args:
            device_id: ID de l'appareil
            websocket: Connexion WebSocket
        """
        if device_id in AudioGroupManager.active_device_connections:
            AudioGroupManager.active_device_connections[device_id].discard(websocket)

            # Supprimer si plus aucune connexion
            if not AudioGroupManager.active_device_connections[device_id]:
                del AudioGroupManager.active_device_connections[device_id]

            logger.info(f"📡 Connexion désenregistrée pour {device_id}")

    @staticmethod
    def get_group_stats(group: dict) -> dict:
        """Retourne les stats d'un groupe"""
        device_ids = group["device_ids"]

        online_count = sum(
            1 for device_id in device_ids
            if device_id in AudioGroupManager.active_device_connections
        )

        return {
            "group_id": group["id"],
            "name": group["name"],
            "total_devices": len(device_ids),
            "online_devices": online_count,
            "is_ready": online_count == len(device_ids)
        }
