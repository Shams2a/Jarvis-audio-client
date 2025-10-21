"""
Module de pairing avec le serveur Jarvis
"""
import uuid
import requests
import logging
from typing import Optional

from .config import ClientConfig

logger = logging.getLogger(__name__)


class PairingManager:
    """Gestionnaire du pairing avec Jarvis"""

    def __init__(self, config: ClientConfig):
        self.config = config

    def generate_device_id(self) -> str:
        """Génère un UUID unique pour l'appareil"""
        return str(uuid.uuid4())

    def register_device(self) -> bool:
        """
        Enregistre l'appareil auprès du service-devices

        Returns:
            True si succès, False sinon
        """
        try:
            # Générer un device_id si pas déjà fait
            if not self.config.device_id:
                self.config.device_id = self.generate_device_id()
                logger.info(f"📱 Device ID généré: {self.config.device_id}")

            # Préparer les données d'enregistrement
            device_data = {
                "device_id": self.config.device_id,
                "name": self.config.device_name,
                "device_type": self.config.device_type,
                "manufacturer": self.config.manufacturer,
                "model": self.config.model,
                "location": self.config.location,
                "capabilities": self._get_capabilities(),
                "metadata": {
                    "sample_rate": self.config.sample_rate,
                    "channels": self.config.channels,
                    "wake_word_enabled": self.config.enable_wake_word
                }
            }

            # Enregistrer l'appareil
            url = f"{self.config.devices_url}/devices/register"
            response = requests.post(url, json=device_data, timeout=10)
            response.raise_for_status()

            result = response.json()

            if result.get("status") == "success":
                logger.info(f"✅ Appareil enregistré avec succès")
                self.config.save()
                return True
            else:
                logger.error(f"❌ Échec d'enregistrement: {result.get('error')}")
                return False

        except Exception as e:
            logger.error(f"❌ Erreur lors de l'enregistrement: {e}")
            return False

    def request_pairing(self) -> Optional[str]:
        """
        Demande un code PIN de pairing

        Returns:
            Code PIN ou None si échec
        """
        try:
            if not self.config.device_id:
                logger.error("❌ Device ID non défini. Exécutez d'abord register_device()")
                return None

            # Demander un code PIN
            url = f"{self.config.devices_url}/pairing/request"
            data = {"device_id": self.config.device_id}

            response = requests.post(url, json=data, timeout=10)
            response.raise_for_status()

            result = response.json()

            if result.get("status") == "success":
                pin_code = result.get("pin_code")
                expires_in = result.get("expires_in", 300)

                logger.info(f"📌 Code PIN de pairing: {pin_code}")
                logger.info(f"⏱️  Expire dans {expires_in} secondes")
                logger.info(f"👉 Entrez ce code dans l'interface Jarvis pour confirmer le pairing")

                return pin_code
            else:
                logger.error(f"❌ Échec de demande de pairing: {result.get('error')}")
                return None

        except Exception as e:
            logger.error(f"❌ Erreur lors de la demande de pairing: {e}")
            return None

    def wait_for_pairing_confirmation(self, pin_code: str, timeout: int = 300) -> bool:
        """
        Attend la confirmation du pairing via WebSocket

        Remplace le polling HTTP par des notifications push en temps réel.

        Args:
            pin_code: Code PIN à vérifier
            timeout: Timeout en secondes

        Returns:
            True si pairing confirmé, False sinon
        """
        logger.info("⏳ En attente de confirmation du pairing via WebSocket...")

        try:
            import asyncio
            return asyncio.run(self._wait_pairing_websocket(timeout))
        except Exception as e:
            logger.warning(f"⚠️ WebSocket non disponible: {e}")
            logger.info("📡 Fallback sur polling HTTP...")
            return self._wait_pairing_polling(pin_code, timeout)

    async def _wait_pairing_websocket(self, timeout: int) -> bool:
        """
        Attend la confirmation via WebSocket (méthode préférée)

        Args:
            timeout: Timeout en secondes

        Returns:
            True si pairing confirmé, False sinon
        """
        import websockets
        import json
        import asyncio

        ws_url = f"ws://{self.config.jarvis_host}:{self.config.service_devices_port}/ws/pairing/{self.config.device_id}"

        try:
            async with websockets.connect(ws_url) as websocket:
                logger.info(f"🔌 Connecté au WebSocket: {ws_url}")

                # Attendre les messages avec timeout
                try:
                    async with asyncio.timeout(timeout):
                        while True:
                            message = await websocket.recv()
                            data = json.loads(message)

                            msg_type = data.get("type")

                            if msg_type == "connected":
                                logger.info("✅ WebSocket connecté, en attente...")

                            elif msg_type == "ping":
                                # Répondre au ping
                                await websocket.send(json.dumps({"type": "pong"}))

                            elif msg_type == "pairing_confirmed":
                                # Pairing confirmé !
                                token = data.get("data", {}).get("device_token")

                                if token:
                                    self.config.device_token = token
                                    self.config.save()

                                    logger.info("✅ Pairing confirmé avec succès!")
                                    logger.info(f"🔑 Token reçu et sauvegardé")
                                    return True

                            elif msg_type == "pairing_expired":
                                logger.warning("⏰ Code PIN expiré")
                                return False

                except asyncio.TimeoutError:
                    logger.warning(f"⏰ Timeout du pairing après {timeout} secondes")
                    return False

        except Exception as e:
            logger.error(f"❌ Erreur WebSocket: {e}")
            raise

    def _wait_pairing_polling(self, pin_code: str, timeout: int) -> bool:
        """
        Attend la confirmation via polling HTTP (fallback)

        Args:
            pin_code: Code PIN
            timeout: Timeout en secondes

        Returns:
            True si pairing confirmé, False sinon
        """
        import time

        logger.info("⏳ Polling HTTP pour confirmation...")

        start_time = time.time()
        check_interval = 5  # Vérifier toutes les 5 secondes

        while time.time() - start_time < timeout:
            try:
                # Vérifier le statut du pairing
                url = f"{self.config.devices_url}/pairing/status/{self.config.device_id}"
                response = requests.get(url, timeout=5)

                if response.status_code == 200:
                    result = response.json()

                    if result.get("status") == "success" and result.get("data", {}).get("is_paired"):
                        # Récupérer le token
                        device_token = result.get("data", {}).get("device_token")

                        if device_token:
                            self.config.device_token = device_token
                            self.config.save()

                            logger.info("✅ Pairing confirmé avec succès!")
                            logger.info(f"🔑 Token reçu et sauvegardé")
                            return True

                # Attendre avant la prochaine vérification
                time.sleep(check_interval)

            except Exception as e:
                logger.debug(f"Erreur lors de la vérification: {e}")
                time.sleep(check_interval)

        logger.warning(f"⏰ Timeout du pairing après {timeout} secondes")
        return False

    def pair(self) -> bool:
        """
        Processus complet de pairing

        Returns:
            True si pairing réussi, False sinon
        """
        logger.info("🔗 Démarrage du processus de pairing...")

        # Étape 1: Enregistrer l'appareil
        if not self.register_device():
            return False

        # Étape 2: Demander un code PIN
        pin_code = self.request_pairing()
        if not pin_code:
            return False

        # Afficher le code PIN de manière visible
        print("\n" + "=" * 50)
        print(f"   CODE PIN DE PAIRING: {pin_code}")
        print("=" * 50)
        print("Entrez ce code dans l'interface Jarvis")
        print("=" * 50 + "\n")

        # Étape 3: Attendre la confirmation
        return self.wait_for_pairing_confirmation(pin_code)

    def unpair(self) -> bool:
        """
        Supprime le pairing de l'appareil

        Returns:
            True si succès, False sinon
        """
        try:
            if not self.config.device_id or not self.config.device_token:
                logger.warning("⚠️ Appareil non appairé")
                return False

            # Révoquer le pairing
            url = f"{self.config.devices_url}/pairing/revoke/{self.config.device_id}"
            headers = {"Authorization": f"Bearer {self.config.device_token}"}

            response = requests.post(url, headers=headers, timeout=10)
            response.raise_for_status()

            # Supprimer les informations locales
            self.config.device_token = None
            self.config.save()

            logger.info("✅ Pairing révoqué avec succès")
            return True

        except Exception as e:
            logger.error(f"❌ Erreur lors de la révocation du pairing: {e}")
            return False

    def _get_capabilities(self) -> list[str]:
        """Retourne les capacités de l'appareil"""
        capabilities = []

        if self.config.device_type in ["microphone", "combo"]:
            capabilities.append("audio_input")

        if self.config.device_type in ["speaker", "combo"]:
            capabilities.append("audio_output")

        if self.config.enable_wake_word:
            capabilities.append("wake_word")

        return capabilities
