"""
Service de gestion des appareils
"""
from typing import List, Optional
from sqlalchemy.orm import Session
from datetime import datetime
import logging

from ..database import DeviceDB
from ..models.device import (
    DeviceCreate,
    DeviceUpdate,
    Device,
    DeviceStatus
)

logger = logging.getLogger(__name__)


class DeviceManager:
    """Gestionnaire d'appareils"""

    @staticmethod
    def create_device(db: Session, device_data: DeviceCreate) -> Optional[Device]:
        """
        Crée un nouvel appareil (non appairé)

        Args:
            db: Session de base de données
            device_data: Données de l'appareil

        Returns:
            L'appareil créé ou None si erreur
        """
        try:
            # Vérifier si l'appareil existe déjà
            existing = db.query(DeviceDB).filter(
                DeviceDB.device_id == device_data.device_id
            ).first()

            if existing:
                logger.warning(f"⚠️ Appareil déjà existant: {device_data.device_id}")
                # Retourner l'appareil existant
                return Device.from_orm(existing)

            # Créer le nouvel appareil (avec user_id=0 temporaire, sera mis à jour au pairing)
            device = DeviceDB(
                device_id=device_data.device_id,
                user_id=0,  # Temporaire
                profile_id=0,  # Temporaire
                name=device_data.name,
                device_type=device_data.device_type.value,
                manufacturer=device_data.manufacturer,
                model=device_data.model,
                location=device_data.location,
                capabilities=[cap.value for cap in device_data.capabilities],
                metadata=device_data.metadata,
                status=DeviceStatus.OFFLINE.value,
                is_paired=False
            )

            db.add(device)
            db.commit()
            db.refresh(device)

            logger.info(f"✅ Appareil créé: {device.name} ({device.device_id})")
            return Device.from_orm(device)

        except Exception as e:
            db.rollback()
            logger.error(f"❌ Erreur lors de la création de l'appareil: {e}")
            return None

    @staticmethod
    def get_device(db: Session, device_id: int) -> Optional[Device]:
        """Récupère un appareil par son ID"""
        device = db.query(DeviceDB).filter(DeviceDB.id == device_id).first()
        return Device.from_orm(device) if device else None

    @staticmethod
    def get_device_by_uuid(db: Session, device_uuid: str) -> Optional[Device]:
        """Récupère un appareil par son UUID"""
        device = db.query(DeviceDB).filter(DeviceDB.device_id == device_uuid).first()
        return Device.from_orm(device) if device else None

    @staticmethod
    def get_user_devices(db: Session, user_id: int, profile_id: int) -> List[Device]:
        """Récupère tous les appareils d'un utilisateur/profil"""
        devices = db.query(DeviceDB).filter(
            DeviceDB.user_id == user_id,
            DeviceDB.profile_id == profile_id
        ).all()
        return [Device.from_orm(d) for d in devices]

    @staticmethod
    def update_device(
        db: Session,
        device_id: int,
        update_data: DeviceUpdate
    ) -> Optional[Device]:
        """
        Met à jour un appareil

        Args:
            db: Session de base de données
            device_id: ID de l'appareil
            update_data: Données à mettre à jour

        Returns:
            L'appareil mis à jour ou None si erreur
        """
        try:
            device = db.query(DeviceDB).filter(DeviceDB.id == device_id).first()

            if not device:
                return None

            # Mettre à jour uniquement les champs fournis
            if update_data.name is not None:
                device.name = update_data.name
            if update_data.location is not None:
                device.location = update_data.location
            if update_data.metadata is not None:
                device.metadata = update_data.metadata

            db.commit()
            db.refresh(device)

            logger.info(f"✅ Appareil mis à jour: {device.name}")
            return Device.from_orm(device)

        except Exception as e:
            db.rollback()
            logger.error(f"❌ Erreur lors de la mise à jour: {e}")
            return None

    @staticmethod
    def update_device_status(
        db: Session,
        device_uuid: str,
        status: DeviceStatus
    ) -> bool:
        """
        Met à jour le statut d'un appareil

        Args:
            db: Session de base de données
            device_uuid: UUID de l'appareil
            status: Nouveau statut

        Returns:
            True si succès, False sinon
        """
        try:
            device = db.query(DeviceDB).filter(
                DeviceDB.device_id == device_uuid
            ).first()

            if not device:
                return False

            device.status = status.value
            device.last_seen = datetime.utcnow()
            db.commit()

            logger.info(f"📊 Statut mis à jour: {device.name} → {status.value}")
            return True

        except Exception as e:
            db.rollback()
            logger.error(f"❌ Erreur lors de la mise à jour du statut: {e}")
            return False

    @staticmethod
    def delete_device(db: Session, device_id: int) -> bool:
        """
        Supprime un appareil

        Args:
            db: Session de base de données
            device_id: ID de l'appareil

        Returns:
            True si succès, False sinon
        """
        try:
            device = db.query(DeviceDB).filter(DeviceDB.id == device_id).first()

            if not device:
                return False

            db.delete(device)
            db.commit()

            logger.info(f"🗑️ Appareil supprimé: {device.name}")
            return True

        except Exception as e:
            db.rollback()
            logger.error(f"❌ Erreur lors de la suppression: {e}")
            return False
