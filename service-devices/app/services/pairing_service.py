"""
Service de gestion du pairing (appairage) des appareils
"""
import string
import random
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session
from jose import jwt
import logging

from ..config import settings
from ..database import PairingTokenDB, DeviceDB
from ..models.pairing import PairingRequest, PairingResponse, PairingToken

logger = logging.getLogger(__name__)


class PairingService:
    """Service de pairing des appareils"""

    @staticmethod
    def generate_pin(length: int = 6) -> str:
        """Génère un code PIN aléatoire"""
        # Utilise des chiffres et lettres majuscules (pas de O, 0, I, 1 pour éviter confusion)
        chars = string.digits + string.ascii_uppercase
        chars = chars.replace('O', '').replace('I', '').replace('0', '')
        return ''.join(random.choice(chars) for _ in range(length))

    @staticmethod
    def create_pairing_request(
        db: Session,
        request: PairingRequest
    ) -> PairingResponse:
        """
        Crée une demande de pairing et génère un code PIN

        Args:
            db: Session de base de données
            request: Requête de pairing

        Returns:
            Réponse avec le code PIN
        """
        try:
            # Vérifier si l'appareil existe déjà
            existing_device = db.query(DeviceDB).filter(
                DeviceDB.device_id == request.device_id
            ).first()

            if existing_device and existing_device.is_paired:
                return PairingResponse(
                    status="error",
                    error="Cet appareil est déjà appairé"
                )

            # Générer un code PIN unique
            pin_code = PairingService.generate_pin(settings.pairing_pin_length)

            # Vérifier l'unicité du PIN
            while db.query(PairingTokenDB).filter(
                PairingTokenDB.pin_code == pin_code,
                PairingTokenDB.used == False
            ).first():
                pin_code = PairingService.generate_pin(settings.pairing_pin_length)

            # Calculer l'expiration
            expires_at = datetime.utcnow() + timedelta(seconds=settings.pairing_expiration)

            # Créer le token de pairing
            pairing_token = PairingTokenDB(
                device_id=request.device_id,
                pin_code=pin_code,
                expires_at=expires_at
            )

            db.add(pairing_token)
            db.commit()

            logger.info(f"📱 Code PIN généré pour device {request.device_id}: {pin_code}")

            return PairingResponse(
                status="success",
                pin_code=pin_code,
                expires_in=settings.pairing_expiration
            )

        except Exception as e:
            db.rollback()
            logger.error(f"❌ Erreur lors de la création du pairing: {e}")
            return PairingResponse(
                status="error",
                error=str(e)
            )

    @staticmethod
    def confirm_pairing(
        db: Session,
        pin_code: str,
        user_id: int,
        profile_id: int
    ) -> Optional[PairingToken]:
        """
        Confirme le pairing avec le code PIN

        Args:
            db: Session de base de données
            pin_code: Code PIN saisi par l'utilisateur
            user_id: ID de l'utilisateur
            profile_id: ID du profil

        Returns:
            Token JWT pour l'appareil ou None si échec
        """
        try:
            # Chercher le token de pairing
            pairing_token = db.query(PairingTokenDB).filter(
                PairingTokenDB.pin_code == pin_code,
                PairingTokenDB.used == False
            ).first()

            if not pairing_token:
                logger.warning(f"⚠️ Code PIN invalide: {pin_code}")
                return None

            # Vérifier l'expiration
            if datetime.utcnow() > pairing_token.expires_at:
                logger.warning(f"⚠️ Code PIN expiré: {pin_code}")
                return None

            # Marquer le token comme utilisé
            pairing_token.used = True

            # Créer ou mettre à jour l'appareil
            device = db.query(DeviceDB).filter(
                DeviceDB.device_id == pairing_token.device_id
            ).first()

            if device:
                device.user_id = user_id
                device.profile_id = profile_id
                device.is_paired = True
                device.status = "online"
            else:
                logger.error(f"❌ Appareil non trouvé: {pairing_token.device_id}")
                return None

            # Générer le JWT pour l'appareil
            token_expires = datetime.utcnow() + timedelta(seconds=settings.jwt_expiration)
            device_jwt = jwt.encode(
                {
                    "device_id": device.device_id,
                    "user_id": user_id,
                    "profile_id": profile_id,
                    "exp": token_expires
                },
                settings.jwt_secret,
                algorithm=settings.jwt_algorithm
            )

            db.commit()

            logger.info(f"✅ Pairing confirmé pour device {device.device_id}")

            # Notifier via WebSocket si disponible
            try:
                from ..services.pairing_websocket import pairing_notification_manager
                import asyncio

                # Créer une task pour l'envoi asynchrone
                asyncio.create_task(
                    pairing_notification_manager.notify_pairing_success(
                        device_id=device.device_id,
                        device_token=device_jwt,
                        user_id=user_id,
                        profile_id=profile_id
                    )
                )
                logger.info(f"📡 Notification WebSocket envoyée pour device {device.device_id}")
            except Exception as e:
                logger.warning(f"⚠️ Impossible d'envoyer notification WebSocket: {e}")

            return PairingToken(
                device_id=device.device_id,
                device_token=device_jwt,
                expires_at=token_expires
            )

        except Exception as e:
            db.rollback()
            logger.error(f"❌ Erreur lors de la confirmation du pairing: {e}")
            return None

    @staticmethod
    def revoke_device(db: Session, device_id: str) -> bool:
        """
        Révoque le pairing d'un appareil

        Args:
            db: Session de base de données
            device_id: ID de l'appareil

        Returns:
            True si succès, False sinon
        """
        try:
            device = db.query(DeviceDB).filter(
                DeviceDB.device_id == device_id
            ).first()

            if not device:
                return False

            device.is_paired = False
            device.status = "offline"
            db.commit()

            logger.info(f"🔓 Pairing révoqué pour device {device_id}")
            return True

        except Exception as e:
            db.rollback()
            logger.error(f"❌ Erreur lors de la révocation: {e}")
            return False
