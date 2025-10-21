"""
Service de gestion de l'historique d'activité des appareils
"""
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import Optional, List
import logging

from ..database import DeviceActivityDB
from ..models.activity import DeviceActivityCreate, ActivityType, ActivitySeverity

logger = logging.getLogger(__name__)


class ActivityService:
    """Service de gestion de l'historique d'activité"""

    @staticmethod
    def log_activity(
        db: Session,
        activity_data: DeviceActivityCreate,
    ) -> DeviceActivityDB:
        """Enregistre une activité"""
        try:
            activity = DeviceActivityDB(
                device_id=activity_data.device_id,
                activity_type=activity_data.activity_type.value,
                description=activity_data.description,
                severity=activity_data.severity.value,
                ip_address=activity_data.ip_address,
                user_agent=activity_data.user_agent,
                activity_metadata=activity_data.metadata,
            )
            db.add(activity)
            db.commit()
            db.refresh(activity)

            logger.info(
                f"📝 Activité enregistrée: {activity_data.activity_type.value} "
                f"pour appareil {activity_data.device_id}"
            )

            return activity
        except Exception as e:
            logger.error(f"❌ Erreur lors de l'enregistrement de l'activité: {e}")
            db.rollback()
            raise

    @staticmethod
    def get_device_activity(
        db: Session,
        device_id: str,
        limit: int = 50,
        offset: int = 0,
        activity_type: Optional[ActivityType] = None,
        severity: Optional[ActivitySeverity] = None,
        days: int = 30,
    ) -> tuple[List[DeviceActivityDB], int]:
        """Récupère l'historique d'activité d'un appareil"""
        query = db.query(DeviceActivityDB).filter(
            DeviceActivityDB.device_id == device_id
        )

        # Filtrer par date (derniers X jours)
        since = datetime.utcnow() - timedelta(days=days)
        query = query.filter(DeviceActivityDB.created_at >= since)

        # Filtres optionnels
        if activity_type:
            query = query.filter(DeviceActivityDB.activity_type == activity_type.value)
        if severity:
            query = query.filter(DeviceActivityDB.severity == severity.value)

        # Total
        total = query.count()

        # Pagination et ordre
        activities = (
            query.order_by(DeviceActivityDB.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

        return activities, total

    @staticmethod
    def get_recent_errors(
        db: Session,
        device_id: str,
        hours: int = 24,
    ) -> List[DeviceActivityDB]:
        """Récupère les erreurs récentes d'un appareil"""
        since = datetime.utcnow() - timedelta(hours=hours)

        return (
            db.query(DeviceActivityDB)
            .filter(
                DeviceActivityDB.device_id == device_id,
                DeviceActivityDB.severity.in_(["error", "critical"]),
                DeviceActivityDB.created_at >= since,
            )
            .order_by(DeviceActivityDB.created_at.desc())
            .all()
        )

    @staticmethod
    def get_connection_stats(
        db: Session,
        device_id: str,
        days: int = 7,
    ) -> dict:
        """Calcule les statistiques de connexion d'un appareil"""
        since = datetime.utcnow() - timedelta(days=days)

        # Compter les connexions/déconnexions
        connections = db.query(DeviceActivityDB).filter(
            DeviceActivityDB.device_id == device_id,
            DeviceActivityDB.activity_type == ActivityType.CONNECTION.value,
            DeviceActivityDB.created_at >= since,
        ).count()

        disconnections = db.query(DeviceActivityDB).filter(
            DeviceActivityDB.device_id == device_id,
            DeviceActivityDB.activity_type == ActivityType.DISCONNECTION.value,
            DeviceActivityDB.created_at >= since,
        ).count()

        errors = db.query(DeviceActivityDB).filter(
            DeviceActivityDB.device_id == device_id,
            DeviceActivityDB.severity.in_(["error", "critical"]),
            DeviceActivityDB.created_at >= since,
        ).count()

        return {
            "connections": connections,
            "disconnections": disconnections,
            "errors": errors,
            "uptime_percentage": (connections / max(connections + disconnections, 1)) * 100,
            "period_days": days,
        }

    @staticmethod
    def cleanup_old_activity(
        db: Session,
        days_to_keep: int = 90,
    ) -> int:
        """Nettoie les anciennes activités (> X jours)"""
        cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)

        deleted = db.query(DeviceActivityDB).filter(
            DeviceActivityDB.created_at < cutoff_date
        ).delete()

        db.commit()

        logger.info(f"🧹 {deleted} activités anciennes supprimées (> {days_to_keep} jours)")

        return deleted
