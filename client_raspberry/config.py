"""
Configuration du client audio Raspberry Pi pour Jarvis
"""
import os
import json
from pathlib import Path
from typing import Optional
from pydantic import BaseModel


class ClientConfig(BaseModel):
    """Configuration du client audio"""

    # Identifiant unique de l'appareil (généré automatiquement)
    device_id: Optional[str] = None
    device_token: Optional[str] = None

    # Information appareil
    device_name: str = "Raspberry Pi Audio Client"
    device_type: str = "combo"  # combo, microphone, speaker
    location: str = "Salon"
    manufacturer: str = "Raspberry Pi"
    model: str = "4B"

    # Serveur Jarvis
    jarvis_host: str = "192.168.1.100"  # IP de votre serveur Jarvis
    service_devices_port: int = 8000
    service_voice_port: int = 8010

    # Audio
    sample_rate: int = 16000
    channels: int = 1
    chunk_size: int = 1024
    format: str = "pcm16"
    use_opus_compression: bool = True  # Utiliser Opus pour réduire la bande passante

    # Wake-word
    enable_wake_word: bool = True
    wake_words: list[str] = ["jarvis"]
    energy_threshold: float = 0.05
    use_porcupine: bool = False  # Utiliser Porcupine au lieu de la détection basique
    porcupine_access_key: Optional[str] = None  # Clé API Picovoice (https://console.picovoice.ai/)

    # Heartbeat
    heartbeat_interval: int = 30  # secondes

    # Fichier de configuration
    config_file: str = str(Path.home() / ".jarvis_client" / "config.json")


    @classmethod
    def load(cls, config_path: Optional[str] = None) -> "ClientConfig":
        """Charge la configuration depuis un fichier"""
        if config_path is None:
            config_path = str(Path.home() / ".jarvis_client" / "config.json")

        config_file = Path(config_path)

        if config_file.exists():
            with open(config_file, 'r') as f:
                data = json.load(f)
                return cls(**data)

        # Configuration par défaut
        return cls()

    def save(self, config_path: Optional[str] = None):
        """Sauvegarde la configuration dans un fichier"""
        if config_path is None:
            config_path = self.config_file

        config_file = Path(config_path)
        config_file.parent.mkdir(parents=True, exist_ok=True)

        with open(config_file, 'w') as f:
            json.dump(self.model_dump(), f, indent=2)

    @property
    def devices_url(self) -> str:
        """URL du service devices"""
        return f"http://{self.jarvis_host}:{self.service_devices_port}"

    @property
    def voice_ws_url(self) -> str:
        """URL WebSocket du service voice"""
        return f"ws://{self.jarvis_host}:{self.service_voice_port}/ws/voice"

    @property
    def is_paired(self) -> bool:
        """Vérifie si l'appareil est appairé"""
        return self.device_id is not None and self.device_token is not None
