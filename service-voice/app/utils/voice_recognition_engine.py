"""
Voice Recognition Engine - Authentification par reconnaissance vocale

Utilise Resemblyzer pour créer des empreintes vocales et identifier les utilisateurs.

Usage:
    # Enregistrement
    embedding = await voice_engine.create_embedding(audio_data)

    # Authentification
    user_id, confidence = await voice_engine.identify_speaker(audio_data, user_embeddings)
"""

import numpy as np
import io
import soundfile as sf
import librosa
from typing import Optional, Tuple, List, Dict, Any
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class VoiceRecognitionEngine:
    """
    Moteur de reconnaissance vocale pour authentification

    Caractéristiques:
    - Extraction d'empreintes vocales (embeddings)
    - Identification de locuteur (speaker identification)
    - Vérification de qualité audio
    - Support multi-utilisateurs
    """

    def __init__(self):
        self.encoder = None
        self.is_loaded = False
        self.embedding_size = 256  # Resemblyzer = 256 dimensions

    def load_model(self) -> bool:
        """
        Charge le modèle Resemblyzer

        Returns:
            True si chargement réussi, False sinon
        """
        try:
            from resemblyzer import VoiceEncoder

            logger.info("🔊 Chargement du modèle Resemblyzer...")
            self.encoder = VoiceEncoder()
            self.is_loaded = True
            logger.info("✅ Modèle Resemblyzer chargé avec succès")
            return True

        except ImportError:
            logger.error("❌ Resemblyzer non installé. Installez-le avec: pip install Resemblyzer")
            self.is_loaded = False
            return False

        except Exception as e:
            logger.error(f"❌ Erreur lors du chargement de Resemblyzer: {e}")
            self.is_loaded = False
            return False

    def unload_model(self):
        """Décharge le modèle de la mémoire"""
        self.encoder = None
        self.is_loaded = False
        logger.info("🔊 Modèle Resemblyzer déchargé")

    def is_model_loaded(self) -> bool:
        """Vérifie si le modèle est chargé"""
        return self.is_loaded and self.encoder is not None

    async def preprocess_audio(
        self,
        audio_data: bytes,
        target_sr: int = 16000,
        normalize: bool = True
    ) -> Tuple[np.ndarray, int]:
        """
        Prétraite l'audio pour reconnaissance vocale

        Args:
            audio_data: Données audio brutes (bytes)
            target_sr: Sample rate cible (Hz)
            normalize: Normaliser l'amplitude

        Returns:
            Tuple (audio_array, sample_rate)
        """
        try:
            # Lire l'audio depuis bytes
            audio_buffer = io.BytesIO(audio_data)
            audio, sr = sf.read(audio_buffer, dtype='float32')

            # Convertir stéréo → mono si nécessaire
            if len(audio.shape) > 1:
                audio = librosa.to_mono(audio.T)

            # Resampler si nécessaire
            if sr != target_sr:
                audio = librosa.resample(audio, orig_sr=sr, target_sr=target_sr)
                sr = target_sr

            # Normaliser
            if normalize:
                max_val = np.abs(audio).max()
                if max_val > 0:
                    audio = audio / max_val

            return audio, sr

        except Exception as e:
            logger.error(f"Erreur prétraitement audio: {e}")
            raise

    async def extract_embedding(
        self,
        audio_data: bytes,
        min_duration: float = 1.0
    ) -> Optional[np.ndarray]:
        """
        Extrait l'empreinte vocale (embedding) d'un audio

        Args:
            audio_data: Données audio (bytes)
            min_duration: Durée minimale requise (secondes)

        Returns:
            Embedding (numpy array de 256 dimensions) ou None si échec
        """
        if not self.is_model_loaded():
            logger.warning("Modèle non chargé, chargement automatique...")
            if not self.load_model():
                raise RuntimeError("Impossible de charger le modèle Resemblyzer")

        try:
            # Prétraiter l'audio
            audio, sr = await self.preprocess_audio(audio_data)

            # Vérifier la durée
            duration = len(audio) / sr
            if duration < min_duration:
                logger.warning(f"Audio trop court: {duration:.2f}s (min: {min_duration}s)")
                return None

            # Extraire l'embedding avec Resemblyzer
            from resemblyzer import preprocess_wav

            # Resemblyzer attend un numpy array 1D
            wav_preprocessed = preprocess_wav(audio, source_sr=sr)

            # Encoder
            embedding = self.encoder.embed_utterance(wav_preprocessed)

            logger.debug(f"Embedding extrait: shape={embedding.shape}, duration={duration:.2f}s")

            return embedding

        except Exception as e:
            logger.error(f"Erreur extraction embedding: {e}")
            return None

    async def compute_similarity(
        self,
        embedding1: np.ndarray,
        embedding2: np.ndarray
    ) -> float:
        """
        Calcule la similarité entre deux embeddings (cosine similarity)

        Args:
            embedding1: Premier embedding
            embedding2: Deuxième embedding

        Returns:
            Score de similarité (0.0 à 1.0)
        """
        try:
            # Cosine similarity
            similarity = np.dot(embedding1, embedding2) / (
                np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
            )

            # Convertir en score 0-1
            similarity = (similarity + 1) / 2  # De [-1, 1] à [0, 1]

            return float(similarity)

        except Exception as e:
            logger.error(f"Erreur calcul similarité: {e}")
            return 0.0

    async def identify_speaker(
        self,
        audio_data: bytes,
        user_embeddings: Dict[int, np.ndarray],
        threshold: float = 0.75,
        top_k: int = 3
    ) -> Dict[str, Any]:
        """
        Identifie le locuteur parmi un ensemble d'utilisateurs enregistrés

        Args:
            audio_data: Audio de la requête
            user_embeddings: Dict {user_id: embedding}
            threshold: Seuil de confiance minimum (0.75 = 75%)
            top_k: Nombre de meilleurs matchs à retourner

        Returns:
            {
                "authenticated": bool,
                "user_id": int | None,
                "confidence": float,
                "top_matches": [{"user_id": int, "confidence": float}, ...]
            }
        """
        try:
            # Extraire embedding de l'audio
            query_embedding = await self.extract_embedding(audio_data)

            if query_embedding is None:
                return {
                    "authenticated": False,
                    "user_id": None,
                    "confidence": 0.0,
                    "top_matches": [],
                    "error": "Impossible d'extraire l'embedding audio"
                }

            # Calculer similarités avec tous les utilisateurs
            similarities = []
            for user_id, user_embedding in user_embeddings.items():
                similarity = await self.compute_similarity(query_embedding, user_embedding)
                similarities.append({
                    "user_id": user_id,
                    "confidence": similarity
                })

            # Trier par confiance décroissante
            similarities.sort(key=lambda x: x["confidence"], reverse=True)

            # Meilleur match
            if len(similarities) > 0:
                best_match = similarities[0]
                authenticated = best_match["confidence"] >= threshold

                return {
                    "authenticated": authenticated,
                    "user_id": best_match["user_id"] if authenticated else None,
                    "confidence": best_match["confidence"],
                    "top_matches": similarities[:top_k],
                    "threshold": threshold
                }
            else:
                return {
                    "authenticated": False,
                    "user_id": None,
                    "confidence": 0.0,
                    "top_matches": [],
                    "error": "Aucun utilisateur enregistré"
                }

        except Exception as e:
            logger.error(f"Erreur identification locuteur: {e}")
            return {
                "authenticated": False,
                "user_id": None,
                "confidence": 0.0,
                "top_matches": [],
                "error": str(e)
            }

    async def assess_audio_quality(
        self,
        audio_data: bytes
    ) -> Dict[str, Any]:
        """
        Évalue la qualité de l'audio pour l'enrollment

        Args:
            audio_data: Données audio

        Returns:
            {
                "quality_score": float (0-1),
                "duration": float,
                "sample_rate": int,
                "snr_estimate": float,
                "is_acceptable": bool,
                "issues": [str, ...]
            }
        """
        try:
            audio, sr = await self.preprocess_audio(audio_data)
            duration = len(audio) / sr

            issues = []
            quality_factors = []

            # 1. Durée
            if duration < 2.0:
                issues.append("Audio trop court (min: 2s)")
                duration_score = duration / 2.0
            elif duration > 10.0:
                issues.append("Audio trop long (max: 10s)")
                duration_score = 0.8
            else:
                duration_score = 1.0
            quality_factors.append(duration_score)

            # 2. Niveau sonore (RMS)
            rms = np.sqrt(np.mean(audio ** 2))
            if rms < 0.01:
                issues.append("Volume trop faible")
                volume_score = rms / 0.01
            elif rms > 0.5:
                issues.append("Volume trop élevé (saturation possible)")
                volume_score = 0.8
            else:
                volume_score = 1.0
            quality_factors.append(volume_score)

            # 3. Estimation Signal-to-Noise Ratio (SNR)
            # Utiliser l'énergie spectrale
            spec_energy = np.sum(np.abs(librosa.stft(audio)) ** 2, axis=0)
            snr_estimate = 10 * np.log10(np.max(spec_energy) / np.mean(spec_energy))

            if snr_estimate < 10:
                issues.append("Bruit de fond élevé")
                snr_score = snr_estimate / 10
            else:
                snr_score = 1.0
            quality_factors.append(snr_score)

            # Score global
            quality_score = np.mean(quality_factors)

            return {
                "quality_score": float(quality_score),
                "duration": float(duration),
                "sample_rate": int(sr),
                "rms_level": float(rms),
                "snr_estimate": float(snr_estimate),
                "is_acceptable": quality_score >= 0.6 and len(issues) == 0,
                "issues": issues
            }

        except Exception as e:
            logger.error(f"Erreur évaluation qualité: {e}")
            return {
                "quality_score": 0.0,
                "is_acceptable": False,
                "issues": [f"Erreur: {str(e)}"]
            }

    async def create_enrollment_embedding(
        self,
        audio_samples: List[bytes],
        min_samples: int = 3
    ) -> Tuple[Optional[np.ndarray], Dict[str, Any]]:
        """
        Crée un embedding d'enrollment à partir de plusieurs échantillons

        Args:
            audio_samples: Liste d'échantillons audio (bytes)
            min_samples: Nombre minimum d'échantillons requis

        Returns:
            Tuple (embedding_final, metadata)
        """
        if len(audio_samples) < min_samples:
            return None, {
                "success": False,
                "error": f"Nombre d'échantillons insuffisant: {len(audio_samples)}/{min_samples}"
            }

        try:
            embeddings = []
            qualities = []
            total_duration = 0.0

            # Extraire embeddings de tous les échantillons
            for i, audio_data in enumerate(audio_samples):
                # Vérifier qualité
                quality = await self.assess_audio_quality(audio_data)
                qualities.append(quality)
                total_duration += quality.get("duration", 0)

                if not quality.get("is_acceptable", False):
                    logger.warning(f"Échantillon {i+1} de qualité insuffisante: {quality.get('issues')}")
                    continue

                # Extraire embedding
                embedding = await self.extract_embedding(audio_data)
                if embedding is not None:
                    embeddings.append(embedding)

            if len(embeddings) < min_samples:
                return None, {
                    "success": False,
                    "error": f"Trop d'échantillons de mauvaise qualité: {len(embeddings)}/{len(audio_samples)} acceptables"
                }

            # Moyenne des embeddings (meilleure représentation)
            final_embedding = np.mean(embeddings, axis=0)

            # Calculer score de qualité global
            avg_quality = np.mean([q.get("quality_score", 0) for q in qualities])

            metadata = {
                "success": True,
                "sample_count": len(embeddings),
                "total_samples": len(audio_samples),
                "total_duration": total_duration,
                "enrollment_quality_score": float(avg_quality),
                "embedding_shape": final_embedding.shape,
                "qualities": qualities
            }

            logger.info(
                f"✅ Enrollment créé: {len(embeddings)} échantillons, "
                f"qualité={avg_quality:.2f}, durée={total_duration:.1f}s"
            )

            return final_embedding, metadata

        except Exception as e:
            logger.error(f"Erreur création enrollment: {e}")
            return None, {
                "success": False,
                "error": str(e)
            }


# Instance globale
voice_recognition_engine = VoiceRecognitionEngine()
