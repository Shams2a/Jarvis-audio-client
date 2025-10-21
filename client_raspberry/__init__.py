"""
Client audio Raspberry Pi pour Jarvis
"""
from .config import ClientConfig
from .pairing import PairingManager
from .audio_capture import AudioCapture
from .audio_playback import AudioPlayback
from .voice_client import VoiceClient
from .wake_word import WakeWordDetector
from .main import JarvisAudioClient

__version__ = "1.0.0"

__all__ = [
    "ClientConfig",
    "PairingManager",
    "AudioCapture",
    "AudioPlayback",
    "VoiceClient",
    "WakeWordDetector",
    "JarvisAudioClient"
]
