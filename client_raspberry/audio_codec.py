"""
Codecs audio pour compression (Opus)
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class OpusCodec:
    """
    Codec Opus pour compression/décompression audio

    Installation:
        pip install opuslib

    Avantages:
    - Compression ~70% (PCM16 16kHz -> Opus ~24kbps)
    - Latence très faible (~5-20ms)
    - Qualité audio excellente
    - Standard pour VoIP et streaming
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        bitrate: int = 24000,
        frame_duration_ms: int = 20
    ):
        """
        Initialise le codec Opus

        Args:
            sample_rate: Taux d'échantillonnage (8000, 12000, 16000, 24000, 48000)
            channels: Nombre de canaux (1=mono, 2=stereo)
            bitrate: Bitrate en bps (6000-510000, recommandé: 24000 pour voix)
            frame_duration_ms: Durée d'une frame (2.5, 5, 10, 20, 40, 60 ms)
        """
        try:
            import opuslib
            self.opuslib = opuslib
        except ImportError:
            logger.error(
                "❌ opuslib non installé. "
                "Installez avec: pip install opuslib"
            )
            raise

        self.sample_rate = sample_rate
        self.channels = channels
        self.bitrate = bitrate
        self.frame_duration_ms = frame_duration_ms

        # Vérifier que le sample_rate est supporté
        if sample_rate not in [8000, 12000, 16000, 24000, 48000]:
            raise ValueError(f"Sample rate {sample_rate} non supporté par Opus")

        # Créer l'encodeur
        self.encoder = opuslib.Encoder(
            sample_rate,
            channels,
            opuslib.APPLICATION_VOIP  # Optimisé pour la voix
        )
        self.encoder.bitrate = bitrate

        # Créer le décodeur
        self.decoder = opuslib.Decoder(sample_rate, channels)

        # Calculer la taille d'une frame
        self.frame_size = int(sample_rate * frame_duration_ms / 1000)

        logger.info(
            f"✅ Opus codec initialisé "
            f"(rate={sample_rate}Hz, channels={channels}, "
            f"bitrate={bitrate}bps, frame={frame_duration_ms}ms)"
        )

    def encode(self, pcm_data: bytes) -> bytes:
        """
        Encode PCM16 vers Opus

        Args:
            pcm_data: Données PCM16 brutes

        Returns:
            Données Opus compressées
        """
        try:
            # Opus attend un nombre exact d'échantillons par frame
            expected_size = self.frame_size * self.channels * 2  # *2 car PCM16 = 2 bytes

            # Padder si nécessaire
            if len(pcm_data) < expected_size:
                pcm_data = pcm_data + b'\x00' * (expected_size - len(pcm_data))
            # Tronquer si trop grand
            elif len(pcm_data) > expected_size:
                pcm_data = pcm_data[:expected_size]

            # Encoder
            opus_data = self.encoder.encode(pcm_data, self.frame_size)

            return opus_data

        except Exception as e:
            logger.error(f"❌ Erreur encodage Opus: {e}")
            return b''

    def decode(self, opus_data: bytes) -> bytes:
        """
        Décode Opus vers PCM16

        Args:
            opus_data: Données Opus compressées

        Returns:
            Données PCM16 brutes
        """
        try:
            # Décoder
            pcm_data = self.decoder.decode(opus_data, self.frame_size)

            return pcm_data

        except Exception as e:
            logger.error(f"❌ Erreur décodage Opus: {e}")
            return b''

    def get_compression_ratio(self, pcm_size: int, opus_size: int) -> float:
        """
        Calcule le ratio de compression

        Args:
            pcm_size: Taille PCM originale
            opus_size: Taille Opus compressée

        Returns:
            Ratio de compression (ex: 0.3 = 70% de compression)
        """
        if pcm_size == 0:
            return 0.0

        return opus_size / pcm_size

    def get_stats(self) -> dict:
        """Retourne les statistiques du codec"""
        return {
            'sample_rate': self.sample_rate,
            'channels': self.channels,
            'bitrate': self.bitrate,
            'frame_duration_ms': self.frame_duration_ms,
            'frame_size': self.frame_size,
        }


class AudioCodecManager:
    """
    Gestionnaire de codecs audio avec fallback sur PCM16

    Utilise Opus si disponible, sinon PCM16 brut
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        use_opus: bool = True
    ):
        """
        Initialise le gestionnaire de codecs

        Args:
            sample_rate: Taux d'échantillonnage
            channels: Nombre de canaux
            use_opus: Utiliser Opus si disponible
        """
        self.sample_rate = sample_rate
        self.channels = channels
        self.codec: Optional[OpusCodec] = None
        self.codec_name = "pcm16"

        if use_opus:
            try:
                self.codec = OpusCodec(
                    sample_rate=sample_rate,
                    channels=channels,
                    bitrate=24000,  # 24kbps pour voix
                    frame_duration_ms=20
                )
                self.codec_name = "opus"
                logger.info("✅ Codec Opus activé")
            except Exception as e:
                logger.warning(f"⚠️ Opus non disponible, utilisation PCM16: {e}")
                self.codec = None
                self.codec_name = "pcm16"

    def encode(self, audio_data: bytes) -> tuple[bytes, str]:
        """
        Encode l'audio avec le codec disponible

        Args:
            audio_data: Audio PCM16 brut

        Returns:
            Tuple (audio_encodé, codec_name)
        """
        if self.codec:
            encoded = self.codec.encode(audio_data)
            return encoded, "opus"
        else:
            # Pas de compression, retourner PCM16 tel quel
            return audio_data, "pcm16"

    def decode(self, audio_data: bytes, codec_name: str) -> bytes:
        """
        Décode l'audio selon le codec spécifié

        Args:
            audio_data: Audio encodé
            codec_name: Nom du codec utilisé

        Returns:
            Audio PCM16 décodé
        """
        if codec_name == "opus" and self.codec:
            return self.codec.decode(audio_data)
        else:
            # Déjà en PCM16
            return audio_data

    def get_codec_name(self) -> str:
        """Retourne le nom du codec actif"""
        return self.codec_name

    def get_stats(self) -> dict:
        """Retourne les statistiques"""
        if self.codec:
            return self.codec.get_stats()
        else:
            return {
                'codec': 'pcm16',
                'sample_rate': self.sample_rate,
                'channels': self.channels
            }
