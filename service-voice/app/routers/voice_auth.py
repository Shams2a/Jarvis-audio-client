"""
Routes pour l'authentification vocale (Voice Authentication)

Endpoints:
- POST /voice/enrollment/start - Démarrer un enrollment
- POST /voice/enrollment/sample - Soumettre un échantillon
- POST /voice/enrollment/complete - Finaliser l'enrollment
- POST /voice/authenticate - Authentifier par voix
- GET /voice/profile/{user_id} - Récupérer profil vocal
- DELETE /voice/profile/{voice_profile_id} - Supprimer profil
- GET /voice/profiles/stats - Statistiques globales
"""

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
import base64
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import numpy as np

from ..models import (
    StandardResponse,
    VoiceEnrollmentStartRequest,
    VoiceEnrollmentStartResponse,
    VoiceEnrollmentSampleRequest,
    VoiceEnrollmentSampleResponse,
    VoiceEnrollmentCompleteRequest,
    VoiceEnrollmentCompleteResponse,
    VoiceAuthenticateRequest,
    VoiceAuthenticateResponse,
    VoiceProfileResponse,
    VoiceProfileStatsResponse,
    VoiceMatchInfo
)
from ..utils.voice_recognition_engine import voice_recognition_engine
from ..logger import logger
from ..config import settings

router = APIRouter(prefix="/voice", tags=["Voice Authentication"])


# ===================================================================
# Dependency: Database connection
# ===================================================================

def get_db():
    """
    Obtenir une connexion à la base de données

    Note: Cette fonction doit être adaptée selon votre setup DB
    Pour l'instant, on simule avec None et on utilisera httpx vers service-memory
    """
    # TODO: Connecter à la vraie DB ou utiliser httpx vers service-memory
    return None


# ===================================================================
# ENROLLMENT ENDPOINTS
# ===================================================================

# Phrases par défaut pour l'enrollment
DEFAULT_ENROLLMENT_PHRASES = [
    "Bonjour Jarvis, c'est moi",
    "Jarvis, quelle heure est-il ?",
    "Jarvis, rappelle-moi demain à dix heures",
    "Jarvis, lance la musique",
    "Jarvis, éteins les lumières du salon"
]

# Cache des sessions d'enrollment en mémoire (temporaire)
# TODO: Remplacer par Redis en production
enrollment_sessions: Dict[str, Dict[str, Any]] = {}


@router.post("/enrollment/start", response_model=StandardResponse[VoiceEnrollmentStartResponse])
async def start_voice_enrollment(
    request: VoiceEnrollmentStartRequest,
    db: Session = Depends(get_db)
):
    """
    Démarre une session d'enrollment vocal pour un utilisateur

    Flow:
    1. Crée une session temporaire (30 minutes)
    2. Génère des phrases à prononcer
    3. Retourne instructions et enrollment_id

    Args:
        request: user_id, profile_id, required_samples

    Returns:
        Session d'enrollment avec instructions
    """
    try:
        # Vérifier que le modèle est chargé
        if not voice_recognition_engine.is_model_loaded():
            logger.info("Modèle voice recognition non chargé, chargement...")
            if not voice_recognition_engine.load_model():
                raise HTTPException(
                    status_code=503,
                    detail="Service de reconnaissance vocale indisponible"
                )

        # TODO: Vérifier que l'utilisateur n'a pas déjà un profil vocal actif
        # db.query(...).filter(user_id=..., is_active=True).first()

        # Générer un ID de session unique
        enrollment_id = str(uuid.uuid4())
        expires_at = datetime.utcnow() + timedelta(minutes=30)

        # Sélectionner les phrases (limiter au nombre requis)
        enrollment_phrases = DEFAULT_ENROLLMENT_PHRASES[:request.required_samples]

        # Créer la session en mémoire
        enrollment_sessions[enrollment_id] = {
            "enrollment_id": enrollment_id,
            "user_id": request.user_id,
            "profile_id": request.profile_id,
            "required_samples": request.required_samples,
            "samples_collected": 0,
            "audio_samples": [],
            "enrollment_phrases": enrollment_phrases,
            "current_phrase_index": 0,
            "status": "in_progress",
            "created_at": datetime.utcnow(),
            "expires_at": expires_at
        }

        # Instructions
        instructions = [
            "Trouvez un endroit calme sans bruit de fond",
            "Parlez naturellement, comme si vous parliez à quelqu'un",
            "Assurez-vous que votre microphone fonctionne bien",
            f"Vous devrez prononcer {request.required_samples} phrases",
            "Chaque phrase doit durer au moins 2 secondes"
        ]

        response_data = VoiceEnrollmentStartResponse(
            enrollment_id=enrollment_id,
            user_id=request.user_id,
            profile_id=request.profile_id,
            required_samples=request.required_samples,
            current_sample=0,
            instructions=instructions,
            enrollment_phrases=enrollment_phrases,
            expires_at=expires_at
        )

        logger.info(
            f"✅ Enrollment démarré: user_id={request.user_id}, "
            f"enrollment_id={enrollment_id}, required_samples={request.required_samples}"
        )

        return StandardResponse.success(response_data)

    except Exception as e:
        logger.error(f"❌ Erreur start_voice_enrollment: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/enrollment/sample", response_model=StandardResponse[VoiceEnrollmentSampleResponse])
async def submit_enrollment_sample(
    request: VoiceEnrollmentSampleRequest,
    db: Session = Depends(get_db)
):
    """
    Soumet un échantillon audio pour l'enrollment

    Flow:
    1. Valide la session d'enrollment
    2. Decode l'audio base64
    3. Évalue la qualité de l'audio
    4. Stocke l'échantillon si acceptable
    5. Retourne le prochain échantillon à enregistrer

    Args:
        request: enrollment_id, sample_number, audio_base64

    Returns:
        Résultat de l'échantillon + prochaine étape
    """
    try:
        # Récupérer la session
        session = enrollment_sessions.get(request.enrollment_id)

        if not session:
            raise HTTPException(
                status_code=404,
                detail=f"Session d'enrollment {request.enrollment_id} introuvable ou expirée"
            )

        # Vérifier expiration
        if session["expires_at"] < datetime.utcnow():
            del enrollment_sessions[request.enrollment_id]
            raise HTTPException(
                status_code=410,
                detail="Session d'enrollment expirée. Veuillez recommencer."
            )

        # Vérifier que le sample_number est cohérent
        if request.sample_number != session["samples_collected"] + 1:
            raise HTTPException(
                status_code=400,
                detail=f"Numéro d'échantillon invalide. Attendu: {session['samples_collected'] + 1}, Reçu: {request.sample_number}"
            )

        # Décoder l'audio
        try:
            audio_data = base64.b64decode(request.audio_base64)
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"Audio base64 invalide: {str(e)}"
            )

        # Évaluer la qualité de l'audio
        quality_result = await voice_recognition_engine.assess_audio_quality(audio_data)

        is_acceptable = quality_result.get("is_acceptable", False)
        quality_score = quality_result.get("quality_score", 0.0)
        issues = quality_result.get("issues", [])

        # Si qualité insuffisante, demander de réessayer
        if not is_acceptable:
            logger.warning(
                f"⚠️ Échantillon {request.sample_number} de mauvaise qualité: {issues}"
            )
            return StandardResponse.success(
                VoiceEnrollmentSampleResponse(
                    enrollment_id=request.enrollment_id,
                    sample_number=request.sample_number,
                    total_samples=session["required_samples"],
                    quality_score=quality_score,
                    is_acceptable=False,
                    issues=issues,
                    next_phrase=session["enrollment_phrases"][session["current_phrase_index"]],
                    is_complete=False
                )
            )

        # Stocker l'échantillon
        session["audio_samples"].append({
            "sample_number": request.sample_number,
            "audio_data": audio_data,
            "quality_score": quality_score,
            "duration": quality_result.get("duration", 0),
            "timestamp": datetime.utcnow().isoformat()
        })

        session["samples_collected"] += 1
        session["current_phrase_index"] = min(
            session["current_phrase_index"] + 1,
            len(session["enrollment_phrases"]) - 1
        )

        is_complete = session["samples_collected"] >= session["required_samples"]

        next_phrase = None
        if not is_complete:
            next_phrase = session["enrollment_phrases"][session["current_phrase_index"]]

        logger.info(
            f"✅ Échantillon {request.sample_number}/{session['required_samples']} accepté "
            f"(qualité={quality_score:.2f})"
        )

        response_data = VoiceEnrollmentSampleResponse(
            enrollment_id=request.enrollment_id,
            sample_number=request.sample_number,
            total_samples=session["required_samples"],
            quality_score=quality_score,
            is_acceptable=True,
            issues=[],
            next_phrase=next_phrase,
            is_complete=is_complete
        )

        return StandardResponse.success(response_data)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur submit_enrollment_sample: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/enrollment/complete", response_model=StandardResponse[VoiceEnrollmentCompleteResponse])
async def complete_voice_enrollment(
    request: VoiceEnrollmentCompleteRequest,
    db: Session = Depends(get_db)
):
    """
    Finalise l'enrollment vocal

    Flow:
    1. Valide que tous les échantillons sont collectés
    2. Crée l'embedding final (moyenne des échantillons)
    3. Stocke le profil vocal en DB
    4. Nettoie la session temporaire

    Args:
        request: enrollment_id

    Returns:
        Profil vocal créé avec metadata
    """
    try:
        # Récupérer la session
        session = enrollment_sessions.get(request.enrollment_id)

        if not session:
            raise HTTPException(
                status_code=404,
                detail=f"Session d'enrollment {request.enrollment_id} introuvable"
            )

        # Vérifier que tous les échantillons sont collectés
        if session["samples_collected"] < session["required_samples"]:
            raise HTTPException(
                status_code=400,
                detail=f"Enrollment incomplet: {session['samples_collected']}/{session['required_samples']} échantillons"
            )

        # Extraire les audio samples
        audio_samples_bytes = [
            sample["audio_data"]
            for sample in session["audio_samples"]
        ]

        # Créer l'embedding d'enrollment
        final_embedding, metadata = await voice_recognition_engine.create_enrollment_embedding(
            audio_samples=audio_samples_bytes,
            min_samples=session["required_samples"]
        )

        if final_embedding is None or not metadata.get("success"):
            raise HTTPException(
                status_code=400,
                detail=f"Échec de création de l'embedding: {metadata.get('error', 'Erreur inconnue')}"
            )

        # Convertir l'embedding en liste pour stockage JSON
        embedding_list = final_embedding.tolist()

        # TODO: Stocker en base de données
        # Pour l'instant, on simule avec une réponse

        voice_profile_id = 999  # Mock ID

        # Seuil de confiance par défaut
        confidence_threshold = 0.75

        logger.info(
            f"✅ Enrollment finalisé: user_id={session['user_id']}, "
            f"quality={metadata['enrollment_quality_score']:.2f}, "
            f"samples={metadata['sample_count']}"
        )

        # Nettoyer la session
        del enrollment_sessions[request.enrollment_id]

        response_data = VoiceEnrollmentCompleteResponse(
            voice_profile_id=voice_profile_id,
            user_id=session["user_id"],
            profile_id=session["profile_id"],
            enrollment_quality_score=metadata["enrollment_quality_score"],
            sample_count=metadata["sample_count"],
            total_duration_seconds=metadata["total_duration"],
            confidence_threshold=confidence_threshold,
            message=f"Votre voix a été enregistrée avec succès ! (Qualité: {metadata['enrollment_quality_score']:.0%})"
        )

        return StandardResponse.success(response_data)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur complete_voice_enrollment: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ===================================================================
# AUTHENTICATION ENDPOINT
# ===================================================================

@router.post("/authenticate", response_model=StandardResponse[VoiceAuthenticateResponse])
async def authenticate_by_voice(
    request: VoiceAuthenticateRequest,
    db: Session = Depends(get_db)
):
    """
    Authentifie un utilisateur par sa voix

    Flow:
    1. Décode l'audio base64
    2. Extrait l'embedding de la voix
    3. Compare avec tous les profils vocaux actifs en DB
    4. Retourne le meilleur match si au-dessus du seuil

    Args:
        request: audio_base64, min_confidence (optionnel)

    Returns:
        Résultat d'authentification avec user_id si succès
    """
    try:
        # Vérifier que le modèle est chargé
        if not voice_recognition_engine.is_model_loaded():
            if not voice_recognition_engine.load_model():
                raise HTTPException(
                    status_code=503,
                    detail="Service de reconnaissance vocale indisponible"
                )

        # Décoder l'audio
        try:
            audio_data = base64.b64decode(request.audio_base64)
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"Audio base64 invalide: {str(e)}"
            )

        # TODO: Récupérer tous les profils vocaux actifs de la DB
        # Pour l'instant, on simule avec un dictionnaire vide
        user_embeddings: Dict[int, np.ndarray] = {}

        # Mock: Ajouter un embedding de test
        # user_embeddings[42] = np.random.rand(256)

        if len(user_embeddings) == 0:
            logger.warning("Aucun profil vocal enregistré")
            return StandardResponse.success(
                VoiceAuthenticateResponse(
                    authenticated=False,
                    user_id=None,
                    profile_id=None,
                    username=None,
                    confidence=0.0,
                    threshold=request.min_confidence,
                    top_matches=[],
                    message="Aucun profil vocal enregistré. Veuillez d'abord enregistrer votre voix."
                )
            )

        # Identifier le locuteur
        identification_result = await voice_recognition_engine.identify_speaker(
            audio_data=audio_data,
            user_embeddings=user_embeddings,
            threshold=request.min_confidence,
            top_k=3
        )

        authenticated = identification_result.get("authenticated", False)
        user_id = identification_result.get("user_id")
        confidence = identification_result.get("confidence", 0.0)
        top_matches_raw = identification_result.get("top_matches", [])

        # Formater les top matches
        top_matches = [
            VoiceMatchInfo(
                user_id=match["user_id"],
                confidence=match["confidence"],
                username=None  # TODO: Récupérer depuis DB
            )
            for match in top_matches_raw
        ]

        if authenticated:
            message = f"Authentification réussie ! Confiance: {confidence:.0%}"
            logger.info(f"✅ Authentification réussie: user_id={user_id}, confidence={confidence:.2f}")
        else:
            if confidence > 0.5:
                message = f"Voix non reconnue avec certitude (confiance: {confidence:.0%})"
            else:
                message = "Voix non reconnue. Veuillez réessayer ou vous authentifier autrement."
            logger.warning(f"⚠️ Authentification échouée: best_match_confidence={confidence:.2f}")

        # TODO: Logger l'authentification en DB (voice_authentication_logs)

        response_data = VoiceAuthenticateResponse(
            authenticated=authenticated,
            user_id=user_id,
            profile_id=None,  # TODO: Récupérer depuis DB
            username=None,  # TODO: Récupérer depuis DB
            confidence=confidence,
            threshold=request.min_confidence,
            top_matches=top_matches,
            message=message
        )

        return StandardResponse.success(response_data)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur authenticate_by_voice: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ===================================================================
# PROFILE MANAGEMENT ENDPOINTS
# ===================================================================

@router.get("/profile/{user_id}", response_model=StandardResponse[VoiceProfileResponse])
async def get_voice_profile(
    user_id: int,
    db: Session = Depends(get_db)
):
    """
    Récupère le profil vocal d'un utilisateur

    Args:
        user_id: ID de l'utilisateur

    Returns:
        Profil vocal avec statistiques
    """
    try:
        # TODO: Récupérer depuis DB
        # SELECT * FROM user_voice_profiles WHERE user_id = ? AND is_active = TRUE

        # Mock pour l'instant
        raise HTTPException(
            status_code=404,
            detail=f"Aucun profil vocal trouvé pour l'utilisateur {user_id}"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Erreur get_voice_profile: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/profile/{voice_profile_id}", response_model=StandardResponse[dict])
async def delete_voice_profile(
    voice_profile_id: int,
    db: Session = Depends(get_db)
):
    """
    Supprime un profil vocal

    Args:
        voice_profile_id: ID du profil vocal

    Returns:
        Confirmation de suppression
    """
    try:
        # TODO: Supprimer depuis DB
        # UPDATE user_voice_profiles SET is_active = FALSE WHERE id = ?
        # ou DELETE FROM user_voice_profiles WHERE id = ?

        logger.info(f"🗑️ Profil vocal {voice_profile_id} supprimé")

        return StandardResponse.success({
            "voice_profile_id": voice_profile_id,
            "message": "Profil vocal supprimé avec succès"
        })

    except Exception as e:
        logger.error(f"❌ Erreur delete_voice_profile: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/profiles/stats", response_model=StandardResponse[VoiceProfileStatsResponse])
async def get_voice_profiles_stats(
    db: Session = Depends(get_db)
):
    """
    Récupère les statistiques globales des profils vocaux

    Returns:
        Statistiques : nombre de profils, taux de succès, etc.
    """
    try:
        # TODO: Requête SQL sur voice_profiles_stats VIEW
        # SELECT * FROM voice_profiles_stats

        # Mock
        stats = VoiceProfileStatsResponse(
            total_profiles=0,
            active_profiles=0,
            verified_profiles=0,
            total_authentications=0,
            successful_authentications=0,
            global_success_rate=0.0
        )

        return StandardResponse.success(stats)

    except Exception as e:
        logger.error(f"❌ Erreur get_voice_profiles_stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))
