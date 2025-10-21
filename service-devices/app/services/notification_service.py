"""
Service de notifications via RabbitMQ
"""
import pika
import json
import logging
from sqlalchemy.orm import Session
from typing import Optional

from ..config import settings
from ..database import DeviceAlertDB, DeviceDB

logger = logging.getLogger(__name__)


class NotificationService:
    """Service de notifications"""

    @staticmethod
    def _get_rabbitmq_connection():
        """Établit une connexion à RabbitMQ"""
        try:
            parameters = pika.URLParameters(settings.rabbitmq_url)
            connection = pika.BlockingConnection(parameters)
            return connection
        except Exception as e:
            logger.error(f"❌ Erreur connexion RabbitMQ: {e}")
            return None

    @staticmethod
    def send_device_event(
        device_id: str,
        event_type: str,
        data: dict,
    ):
        """Envoie un événement concernant un appareil"""
        try:
            connection = NotificationService._get_rabbitmq_connection()
            if not connection:
                logger.warning("⚠️ Pas de connexion RabbitMQ, notification non envoyée")
                return

            channel = connection.channel()
            channel.exchange_declare(
                exchange='device_events',
                exchange_type='topic',
                durable=True
            )

            message = {
                "device_id": device_id,
                "event_type": event_type,
                "data": data,
                "timestamp": json.dumps(None, default=str),
            }

            routing_key = f"device.{event_type}"

            channel.basic_publish(
                exchange='device_events',
                routing_key=routing_key,
                body=json.dumps(message),
                properties=pika.BasicProperties(
                    delivery_mode=2,  # Persistent
                    content_type='application/json',
                )
            )

            connection.close()

            logger.info(f"📤 Événement envoyé: {event_type} pour appareil {device_id}")

        except Exception as e:
            logger.error(f"❌ Erreur envoi notification: {e}")

    @staticmethod
    def send_alert_notification(db: Session, alert: DeviceAlertDB):
        """Envoie une notification pour une nouvelle alerte"""
        try:
            device = db.query(DeviceDB).filter(
                DeviceDB.device_id == alert.device_id
            ).first()

            data = {
                "alert_id": alert.id,
                "alert_type": alert.alert_type,
                "title": alert.title,
                "message": alert.message,
                "severity": alert.severity,
                "device_name": device.name if device else "Unknown",
                "user_id": device.user_id if device else None,
                "profile_id": device.profile_id if device else None,
            }

            NotificationService.send_device_event(
                device_id=alert.device_id,
                event_type="alert",
                data=data,
            )

        except Exception as e:
            logger.error(f"❌ Erreur envoi notification d'alerte: {e}")

    @staticmethod
    def send_connection_notification(
        device_id: str,
        device_name: str,
        user_id: int,
        profile_id: int,
        is_connected: bool,
    ):
        """Envoie une notification de connexion/déconnexion"""
        event_type = "connection" if is_connected else "disconnection"

        data = {
            "device_name": device_name,
            "user_id": user_id,
            "profile_id": profile_id,
            "status": "connected" if is_connected else "disconnected",
        }

        NotificationService.send_device_event(
            device_id=device_id,
            event_type=event_type,
            data=data,
        )
