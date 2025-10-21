"""
Middleware d'authentification JWT pour les appareils
"""
import logging
from fastapi import Request, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from typing import Optional
from datetime import datetime

from ..config import settings

logger = logging.getLogger(__name__)

security = HTTPBearer()


class JWTAuth:
    """Gestionnaire d'authentification JWT"""

    @staticmethod
    def verify_device_token(token: str) -> dict:
        """
        Vérifie et décode un token JWT d'appareil

        Args:
            token: Token JWT

        Returns:
            Payload du token décodé

        Raises:
            HTTPException: Si le token est invalide
        """
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret,
                algorithms=[settings.jwt_algorithm]
            )

            # Vérifier l'expiration
            exp = payload.get("exp")
            if exp and datetime.utcnow().timestamp() > exp:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token expiré"
                )

            # Vérifier les champs requis
            required_fields = ["device_id", "user_id", "profile_id"]
            for field in required_fields:
                if field not in payload:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail=f"Token invalide: champ '{field}' manquant"
                    )

            return payload

        except JWTError as e:
            logger.error(f"❌ Erreur JWT: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token invalide"
            )

    @staticmethod
    def get_device_from_token(credentials: HTTPAuthorizationCredentials) -> dict:
        """
        Extrait les informations de l'appareil depuis le token

        Args:
            credentials: Credentials HTTP Bearer

        Returns:
            dict avec device_id, user_id, profile_id
        """
        token = credentials.credentials
        return JWTAuth.verify_device_token(token)

    @staticmethod
    def require_device_auth(token: str) -> dict:
        """
        Vérifie l'authentification d'un appareil

        Utilisé comme dépendance FastAPI

        Args:
            token: Token depuis l'en-tête Authorization

        Returns:
            Informations de l'appareil
        """
        return JWTAuth.verify_device_token(token)


def get_device_token_from_header(request: Request) -> Optional[str]:
    """
    Extrait le token JWT de l'en-tête Authorization

    Args:
        request: Requête HTTP

    Returns:
        Token JWT ou None
    """
    auth_header = request.headers.get("Authorization")

    if not auth_header:
        return None

    parts = auth_header.split()

    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None

    return parts[1]


async def require_device_authentication(request: Request) -> dict:
    """
    Middleware pour vérifier l'authentification JWT

    Utilisé comme dépendance FastAPI pour protéger les routes

    Args:
        request: Requête HTTP

    Returns:
        Informations de l'appareil

    Raises:
        HTTPException: Si non authentifié
    """
    token = get_device_token_from_header(request)

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token d'authentification manquant",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return JWTAuth.verify_device_token(token)


async def optional_device_authentication(request: Request) -> Optional[dict]:
    """
    Authentification optionnelle (ne rejette pas si pas de token)

    Utilisé pour les endpoints qui peuvent fonctionner avec ou sans auth

    Args:
        request: Requête HTTP

    Returns:
        Informations de l'appareil ou None
    """
    token = get_device_token_from_header(request)

    if not token:
        return None

    try:
        return JWTAuth.verify_device_token(token)
    except HTTPException:
        return None
