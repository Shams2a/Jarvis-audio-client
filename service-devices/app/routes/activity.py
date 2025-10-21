"""
Routes API pour l'historique d'activité
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional

from ..database import get_db
from ..models.activity import (
    DeviceActivity,
    DeviceActivityCreate,
    DeviceActivityList,
    ActivityType,
    ActivitySeverity,
)
from ..services.activity_service import ActivityService

router = APIRouter(prefix="/api/activity", tags=["activity"])


@router.post("", response_model=DeviceActivity)
async def log_activity(
    activity_data: DeviceActivityCreate,
    db: Session = Depends(get_db),
):
    """Enregistre une nouvelle activité"""
    activity = ActivityService.log_activity(db, activity_data)
    return DeviceActivity.model_validate(activity)


@router.get("/device/{device_id}", response_model=DeviceActivityList)
async def get_device_activity(
    device_id: str,
    activity_type: Optional[ActivityType] = None,
    severity: Optional[ActivitySeverity] = None,
    days: int = Query(30, ge=1, le=365),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Récupère l'historique d'activité d'un appareil"""
    activities, total = ActivityService.get_device_activity(
        db,
        device_id,
        limit=limit,
        offset=offset,
        activity_type=activity_type,
        severity=severity,
        days=days,
    )

    # Convertir en modèles Pydantic
    activity_models = [DeviceActivity.model_validate(act) for act in activities]

    page = (offset // limit) + 1

    return DeviceActivityList(
        data=activity_models,
        total=total,
        page=page,
        page_size=limit,
    )


@router.get("/device/{device_id}/errors")
async def get_device_errors(
    device_id: str,
    hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_db),
):
    """Récupère les erreurs récentes d'un appareil"""
    errors = ActivityService.get_recent_errors(db, device_id, hours)

    # Convertir en modèles Pydantic
    error_models = [DeviceActivity.model_validate(err) for err in errors]

    return {
        "status": "success",
        "device_id": device_id,
        "hours": hours,
        "total_errors": len(error_models),
        "data": error_models,
    }


@router.get("/device/{device_id}/stats")
async def get_device_stats(
    device_id: str,
    days: int = Query(7, ge=1, le=90),
    db: Session = Depends(get_db),
):
    """Récupère les statistiques de connexion d'un appareil"""
    stats = ActivityService.get_connection_stats(db, device_id, days)

    return {
        "status": "success",
        "device_id": device_id,
        "stats": stats,
    }


@router.post("/cleanup")
async def cleanup_old_activity(
    days_to_keep: int = Query(90, ge=30, le=365),
    db: Session = Depends(get_db),
):
    """Nettoie les anciennes activités"""
    deleted = ActivityService.cleanup_old_activity(db, days_to_keep)

    return {
        "status": "success",
        "deleted_count": deleted,
        "message": f"{deleted} activité(s) supprimée(s) (> {days_to_keep} jours)",
    }
