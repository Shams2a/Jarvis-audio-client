"""
Service de gestion des alertes sur les appareils
"""
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import Optional, List
import logging
import json

from ..database import DeviceAlertDB, DeviceDB
from ..models.alert import DeviceAlertCreate, AlertType, AlertSeverity
from ..services.notification_service import NotificationService

logger = logging.getLogger(__name__)


class AlertService:
    """Service de gestion des alertes"""

    @staticmethod
    def create_alert(
        db: Session,
        alert_data: DeviceAlertCreate,
    ) -> DeviceAlertDB:
        """Crée une nouvelle alerte"""
        try:
            # Vérifier si une alerte similaire non résolue existe déjà
            existing = db.query(DeviceAlertDB).filter(
                DeviceAlertDB.device_id == alert_data.device_id,
                DeviceAlertDB.alert_type == alert_data.alert_type.value,
                DeviceAlertDB.is_resolved == False,
            ).first()

            if existing:
                logger.info(f"⚠️ Alerte similaire déjà active pour {alert_data.device_id}")
                return existing

            alert = DeviceAlertDB(
                device_id=alert_data.device_id,
                alert_type=alert_data.alert_type.value,
                title=alert_data.title,
                message=alert_data.message,
                severity=alert_data.severity.value,
                alert_metadata=alert_data.metadata,
            )
            db.add(alert)
            db.commit()
            db.refresh(alert)

            logger.warning(
                f"🚨 Alerte créée: {alert_data.alert_type.value} "
                f"pour appareil {alert_data.device_id} - {alert_data.title}"
            )

            # Envoyer une notification
            NotificationService.send_alert_notification(db, alert)

            return alert
        except Exception as e:
            logger.error(f"❌ Erreur lors de la création de l'alerte: {e}")
            db.rollback()
            raise

    @staticmethod
    def resolve_alert(
        db: Session,
        alert_id: int,
    ) -> Optional[DeviceAlertDB]:
        """Résout une alerte"""
        alert = db.query(DeviceAlertDB).filter(DeviceAlertDB.id == alert_id).first()

        if not alert:
            return None

        alert.is_resolved = True
        alert.resolved_at = datetime.utcnow()

        db.commit()
        db.refresh(alert)

        logger.info(f"✅ Alerte {alert_id} résolue pour appareil {alert.device_id}")

        return alert

    @staticmethod
    def get_device_alerts(
        db: Session,
        device_id: str,
        include_resolved: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[List[DeviceAlertDB], int]:
        """Récupère les alertes d'un appareil"""
        query = db.query(DeviceAlertDB).filter(
            DeviceAlertDB.device_id == device_id
        )

        if not include_resolved:
            query = query.filter(DeviceAlertDB.is_resolved == False)

        total = query.count()

        alerts = (
            query.order_by(DeviceAlertDB.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

        return alerts, total

    @staticmethod
    def get_all_active_alerts(
        db: Session,
        severity: Optional[AlertSeverity] = None,
        limit: int = 100,
    ) -> List[DeviceAlertDB]:
        """Récupère toutes les alertes actives"""
        query = db.query(DeviceAlertDB).filter(
            DeviceAlertDB.is_resolved == False
        )

        if severity:
            query = query.filter(DeviceAlertDB.severity == severity.value)

        return query.order_by(DeviceAlertDB.created_at.desc()).limit(limit).all()

    @staticmethod
    def check_offline_devices(db: Session, threshold_minutes: int = 30):
        """Vérifie les appareils offline trop longtemps et crée des alertes"""
        threshold = datetime.utcnow() - timedelta(minutes=threshold_minutes)

        offline_devices = db.query(DeviceDB).filter(
            DeviceDB.status == "offline",
            DeviceDB.last_seen < threshold,
            DeviceDB.is_paired == True,
        ).all()

        for device in offline_devices:
            # Calculer depuis combien de temps l'appareil est offline
            offline_duration = datetime.utcnow() - (device.last_seen or datetime.utcnow())
            offline_hours = offline_duration.total_seconds() / 3600

            alert_data = DeviceAlertCreate(
                device_id=device.device_id,
                alert_type=AlertType.OFFLINE_TOO_LONG,
                title=f"Appareil {device.name} hors ligne",
                message=f"L'appareil {device.name} est hors ligne depuis {offline_hours:.1f}h",
                severity=AlertSeverity.WARNING if offline_hours < 24 else AlertSeverity.ERROR,
                metadata={
                    "offline_hours": offline_hours,
                    "last_seen": device.last_seen.isoformat() if device.last_seen else None,
                },
            )

            AlertService.create_alert(db, alert_data)

        logger.info(f"🔍 Vérification offline: {len(offline_devices)} appareils trouvés")

        return len(offline_devices)

    @staticmethod
    def auto_resolve_alerts(db: Session):
        """Résout automatiquement les alertes qui ne sont plus d'actualité"""
        resolved_count = 0

        # Alertes "offline_too_long" pour des appareils maintenant online
        offline_alerts = db.query(DeviceAlertDB).filter(
            DeviceAlertDB.alert_type == AlertType.OFFLINE_TOO_LONG.value,
            DeviceAlertDB.is_resolved == False,
        ).all()

        for alert in offline_alerts:
            device = db.query(DeviceDB).filter(
                DeviceDB.device_id == alert.device_id
            ).first()

            if device and device.status in ["online", "active"]:
                AlertService.resolve_alert(db, alert.id)
                resolved_count += 1

        if resolved_count > 0:
            logger.info(f"✅ {resolved_count} alertes auto-résolues")

        return resolved_count
