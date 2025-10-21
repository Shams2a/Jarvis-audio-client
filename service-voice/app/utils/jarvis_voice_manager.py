"""
Jarvis Voice Manager - Gestion de la voix unique de JARVIS

Ce module garantit que Jarvis parle toujours avec LA MÊME voix cohérente.

Usage:
    from app.utils.jarvis_voice_manager import jarvis_voice

    # Faire parler Jarvis
    audio = await jarvis_voice.speak("Bonjour, je suis Jarvis")

    # Avec émotion (si supporté)
    audio = await jarvis_voice.speak("Félicitations !", emotion="happy")
"""

from typing import Optional, Literal, Dict, Any
from enum import Enum
import logging

from .tts_engine import tts_engine
from ..config import settings

logger = logging.getLogger(__name__)


class JarvisEmotion(str, Enum):
    """
    Émotions que Jarvis peut exprimer

    Note: Les émotions sont simulées via ajustements de vitesse/pitch
    Une vraie implémentation nécessiterait un modèle TTS émotionnel
    """
    NEUTRAL = "neutral"      # Ton professionnel standard
    HAPPY = "happy"          # Joyeux, enthousiaste
    SAD = "sad"              # Empathique, doux
    CALM = "calm"            # Rassurant, lent
    URGENT = "urgent"        # Rapide, alerte
    FRIENDLY = "friendly"    # Chaleureux, décontracté


class JarvisTone(str, Enum):
    """Tonalités de voix de Jarvis"""
    PROFESSIONAL = "professional"  # Formel, précis
    CASUAL = "casual"             # Décontracté, amical
    FORMAL = "formal"             # Très formel, cérémonieux


class VoiceSettings:
    """
    Configuration de la voix de Jarvis

    Cette classe centralise TOUS les paramètres vocaux pour garantir
    la cohérence de la voix de Jarvis à travers toute l'application.
    """

    # ============================================================
    # VOIX PRINCIPALE (NE JAMAIS CHANGER SANS MIGRATION)
    # ============================================================

    # Voix Piper française - Choisir UNE SEULE voix
    # Options disponibles:
    # - fr_FR-upmc-medium: Voix féminine claire, naturelle (DEFAULT)
    # - fr_FR-siwis-medium: Voix féminine alternative
    # - fr_FR-siwis-low: Version légère
    # - fr_FR-mls-medium: Voix masculine professionnelle
    # - fr_FR-tom-medium: Voix masculine alternative
    # - fr_FR-gilles-low: Voix masculine grave

    JARVIS_VOICE_ID: str = "fr_FR-upmc-medium"
    JARVIS_VOICE_ENGINE: str = "piper"  # piper, coqui, elevenlabs

    # ============================================================
    # PARAMÈTRES VOCAUX DE JARVIS
    # ============================================================

    # Vitesse de parole
    JARVIS_SPEED: float = 0.95  # Légèrement plus lent pour clarté (0.5-2.0)

    # Pitch (fréquence) - si supporté par le modèle
    JARVIS_PITCH: float = 0.0  # Neutre (-1.0 à +1.0)

    # Volume relatif
    JARVIS_VOLUME: float = 1.0  # Normal (0.0-2.0)

    # ============================================================
    # PERSONNALITÉ VOCALE
    # ============================================================

    # Ton par défaut
    JARVIS_DEFAULT_TONE: JarvisTone = JarvisTone.PROFESSIONAL

    # Formalité
    JARVIS_FORMALITY: Literal["formal", "informal"] = "formal"

    # ============================================================
    # FALLBACK ET SÉCURITÉ
    # ============================================================

    # Voix de secours si la principale n'est pas disponible
    JARVIS_FALLBACK_VOICE: str = "fr_FR-mls-medium"

    # Permettre override temporaire (par exemple pour tests)
    ALLOW_VOICE_OVERRIDE: bool = False  # False en production

    # ============================================================
    # ADAPTATIONS ÉMOTIONNELLES
    # ============================================================

    # Modifications de paramètres selon l'émotion
    EMOTION_ADAPTATIONS: Dict[str, Dict[str, float]] = {
        "neutral": {
            "speed_modifier": 1.0,
            "pitch_modifier": 0.0,
            "volume_modifier": 1.0
        },
        "happy": {
            "speed_modifier": 1.1,   # Plus rapide
            "pitch_modifier": 0.1,   # Pitch légèrement plus haut
            "volume_modifier": 1.1   # Légèrement plus fort
        },
        "sad": {
            "speed_modifier": 0.9,   # Plus lent
            "pitch_modifier": -0.1,  # Pitch plus bas
            "volume_modifier": 0.9   # Légèrement plus doux
        },
        "calm": {
            "speed_modifier": 0.85,  # Lent et posé
            "pitch_modifier": -0.05,
            "volume_modifier": 0.95
        },
        "urgent": {
            "speed_modifier": 1.2,   # Rapide
            "pitch_modifier": 0.05,
            "volume_modifier": 1.15  # Plus fort
        },
        "friendly": {
            "speed_modifier": 1.05,
            "pitch_modifier": 0.05,
            "volume_modifier": 1.0
        }
    }


class JarvisVoiceManager:
    """
    Gestionnaire centralisé de la voix de JARVIS

    Responsabilités:
    - Garantir l'utilisation d'UNE SEULE voix cohérente
    - Valider la disponibilité de la voix au démarrage
    - Gérer les adaptations émotionnelles
    - Logger toutes les synthèses vocales
    - Fournir des fallbacks en cas d'erreur

    Usage:
        jarvis_voice = JarvisVoiceManager()
        audio = await jarvis_voice.speak("Bonjour")
    """

    def __init__(self):
        """Initialise le gestionnaire de voix"""
        self.settings = VoiceSettings()
        self.voice_id = self._validate_voice()
        self.current_tone = self.settings.JARVIS_DEFAULT_TONE
        self._log_voice_config()

    def _validate_voice(self) -> str:
        """
        Valide que la voix Jarvis est disponible

        Returns:
            voice_id validé (ou fallback si indisponible)
        """
        voice_id = self.settings.JARVIS_VOICE_ID

        # TODO: Vérifier disponibilité réelle du modèle
        # Pour l'instant, on assume qu'elle est disponible

        if not self._is_voice_available(voice_id):
            logger.error(
                f"❌ Voix Jarvis indisponible: {voice_id}"
            )
            logger.info(
                f"🔄 Utilisation de la voix de secours: {self.settings.JARVIS_FALLBACK_VOICE}"
            )
            return self.settings.JARVIS_FALLBACK_VOICE

        return voice_id

    def _is_voice_available(self, voice_id: str) -> bool:
        """
        Vérifie si une voix est disponible

        Args:
            voice_id: ID de la voix à vérifier

        Returns:
            True si disponible
        """
        # TODO: Implémenter vérification réelle
        # Pour l'instant, on retourne True
        return True

    def _log_voice_config(self):
        """Log la configuration vocale au démarrage"""
        logger.info("=" * 60)
        logger.info("🎙️  CONFIGURATION VOIX JARVIS")
        logger.info("=" * 60)
        logger.info(f"  Voix ID        : {self.voice_id}")
        logger.info(f"  Moteur         : {self.settings.JARVIS_VOICE_ENGINE}")
        logger.info(f"  Vitesse        : {self.settings.JARVIS_SPEED}")
        logger.info(f"  Ton            : {self.settings.JARVIS_DEFAULT_TONE.value}")
        logger.info(f"  Formalité      : {self.settings.JARVIS_FORMALITY}")
        logger.info(f"  Fallback       : {self.settings.JARVIS_FALLBACK_VOICE}")
        logger.info("=" * 60)

    async def speak(
        self,
        text: str,
        emotion: Optional[JarvisEmotion] = None,
        tone: Optional[JarvisTone] = None,
        speed_override: Optional[float] = None,
        output_format: Literal["wav", "mp3", "ogg"] = "wav"
    ) -> Dict[str, Any]:
        """
        Fait parler Jarvis avec SA voix unique

        Args:
            text: Texte à synthétiser
            emotion: Émotion à exprimer (optional)
            tone: Ton à utiliser (optional, override default)
            speed_override: Vitesse custom (optional, override config)
            output_format: Format audio de sortie

        Returns:
            {
                "audio_data": bytes,
                "audio_base64": str,
                "duration_seconds": float,
                "sample_rate": int,
                "processing_time_ms": float,
                "voice_used": str,
                "emotion": str,
                "tone": str
            }

        Example:
            # Parler normalement
            audio = await jarvis_voice.speak("Bonjour")

            # Avec émotion
            audio = await jarvis_voice.speak(
                "Félicitations !",
                emotion=JarvisEmotion.HAPPY
            )

            # Ton casual
            audio = await jarvis_voice.speak(
                "Salut, comment ça va ?",
                tone=JarvisTone.CASUAL
            )
        """
        # Déterminer les paramètres
        actual_tone = tone or self.current_tone
        actual_emotion = emotion or JarvisEmotion.NEUTRAL

        # Calculer vitesse avec modification émotionnelle
        base_speed = speed_override or self.settings.JARVIS_SPEED
        emotion_adaptation = self.settings.EMOTION_ADAPTATIONS.get(
            actual_emotion.value,
            self.settings.EMOTION_ADAPTATIONS["neutral"]
        )
        final_speed = base_speed * emotion_adaptation["speed_modifier"]

        # TOUJOURS utiliser LA MÊME voix (sauf si override autorisé)
        voice_to_use = self.voice_id

        # Log de la synthèse
        logger.debug(
            f"🎙️ Jarvis speak: '{text[:50]}...' "
            f"(voice={voice_to_use}, emotion={actual_emotion.value}, "
            f"speed={final_speed:.2f})"
        )

        try:
            # Synthèse avec le moteur TTS
            result = await tts_engine.synthesize(
                text=text,
                voice=voice_to_use,
                speed=final_speed,
                output_format=output_format
            )

            # Ajouter métadonnées Jarvis
            result["voice_used"] = voice_to_use
            result["emotion"] = actual_emotion.value
            result["tone"] = actual_tone.value
            result["is_jarvis_voice"] = True

            logger.debug(
                f"✅ Synthèse réussie: {result['duration_seconds']:.2f}s "
                f"({result['processing_time_ms']:.0f}ms)"
            )

            return result

        except Exception as e:
            logger.error(f"❌ Erreur synthèse Jarvis: {e}")

            # Fallback sur voix de secours
            if voice_to_use != self.settings.JARVIS_FALLBACK_VOICE:
                logger.warning(f"🔄 Tentative avec voix de secours...")
                try:
                    result = await tts_engine.synthesize(
                        text=text,
                        voice=self.settings.JARVIS_FALLBACK_VOICE,
                        speed=final_speed,
                        output_format=output_format
                    )
                    result["voice_used"] = self.settings.JARVIS_FALLBACK_VOICE
                    result["is_fallback"] = True
                    return result
                except Exception as e2:
                    logger.error(f"❌ Fallback échoué: {e2}")

            raise

    async def speak_streaming(
        self,
        text: str,
        emotion: Optional[JarvisEmotion] = None,
        speed_override: Optional[float] = None
    ):
        """
        Synthèse en streaming (pour WebSocket)

        Args:
            text: Texte à synthétiser
            emotion: Émotion (optional)
            speed_override: Vitesse custom (optional)

        Yields:
            bytes: Chunks audio au fur et à mesure
        """
        # Calculer vitesse
        actual_emotion = emotion or JarvisEmotion.NEUTRAL
        base_speed = speed_override or self.settings.JARVIS_SPEED
        emotion_adaptation = self.settings.EMOTION_ADAPTATIONS.get(
            actual_emotion.value,
            self.settings.EMOTION_ADAPTATIONS["neutral"]
        )
        final_speed = base_speed * emotion_adaptation["speed_modifier"]

        logger.debug(
            f"🎙️ Jarvis speak (streaming): '{text[:50]}...' "
            f"(emotion={actual_emotion.value})"
        )

        # Stream depuis TTS engine
        async for audio_chunk in tts_engine.synthesize_streaming(
            text=text,
            speed=final_speed
        ):
            yield audio_chunk

    def set_tone(self, tone: JarvisTone):
        """
        Change le ton par défaut de Jarvis

        Args:
            tone: Nouveau ton

        Example:
            jarvis_voice.set_tone(JarvisTone.CASUAL)
        """
        self.current_tone = tone
        logger.info(f"🎙️ Ton Jarvis changé: {tone.value}")

    def get_voice_info(self) -> Dict[str, Any]:
        """
        Retourne les informations de configuration vocale

        Returns:
            Dictionnaire avec toutes les infos
        """
        return {
            "voice_id": self.voice_id,
            "engine": self.settings.JARVIS_VOICE_ENGINE,
            "default_speed": self.settings.JARVIS_SPEED,
            "default_tone": self.current_tone.value,
            "formality": self.settings.JARVIS_FORMALITY,
            "fallback_voice": self.settings.JARVIS_FALLBACK_VOICE,
            "available_emotions": [e.value for e in JarvisEmotion],
            "available_tones": [t.value for t in JarvisTone]
        }

    def validate_consistency(self) -> bool:
        """
        Valide que la voix de Jarvis est cohérente

        Vérifie que:
        - La voix principale est disponible
        - Les paramètres sont dans les limites
        - Le fallback est disponible

        Returns:
            True si tout est OK
        """
        issues = []

        # Vérifier voix principale
        if not self._is_voice_available(self.voice_id):
            issues.append(f"Voix principale indisponible: {self.voice_id}")

        # Vérifier fallback
        if not self._is_voice_available(self.settings.JARVIS_FALLBACK_VOICE):
            issues.append(f"Voix fallback indisponible: {self.settings.JARVIS_FALLBACK_VOICE}")

        # Vérifier paramètres
        if not (0.5 <= self.settings.JARVIS_SPEED <= 2.0):
            issues.append(f"Vitesse invalide: {self.settings.JARVIS_SPEED}")

        if issues:
            logger.error("❌ Validation voix Jarvis échouée:")
            for issue in issues:
                logger.error(f"  - {issue}")
            return False

        logger.info("✅ Validation voix Jarvis OK")
        return True


# ============================================================
# Instance globale - À utiliser partout dans l'application
# ============================================================

jarvis_voice = JarvisVoiceManager()


# ============================================================
# Helper functions pour compatibilité
# ============================================================

async def jarvis_speak(text: str, **kwargs) -> Dict[str, Any]:
    """
    Raccourci pour faire parler Jarvis

    Args:
        text: Texte à synthétiser
        **kwargs: Arguments optionnels (emotion, tone, etc.)

    Returns:
        Résultat de synthèse
    """
    return await jarvis_voice.speak(text, **kwargs)
