"""
Routes API pour la gestion des alertes
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional

from ..database import get_db
from ..models.alert import (
    DeviceAlert,
    DeviceAlertCreate,
    DeviceAlertList,
    DeviceAlertResolve,
    AlertType,
    AlertSeverity,
)
from ..services.alert_service import AlertService

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.post("", response_model=DeviceAlert)
async def create_alert(
    alert_data: DeviceAlertCreate,
    db: Session = Depends(get_db),
):
    """Crée une nouvelle alerte"""
    alert = AlertService.create_alert(db, alert_data)
    return alert


@router.get("", response_model=DeviceAlertList)
async def get_all_alerts(
    severity: Optional[AlertSeverity] = None,
    include_resolved: bool = False,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Récupère toutes les alertes actives"""
    if include_resolved:
        # TODO: Implémenter pagination pour toutes les alertes
        alerts = AlertService.get_all_active_alerts(db, severity, limit)
        total = len(alerts)
        unresolved = sum(1 for a in alerts if not a.is_resolved)
    else:
        alerts = AlertService.get_all_active_alerts(db, severity, limit)
        total = len(alerts)
        unresolved = total

    # Convertir les résultats DB en modèles Pydantic
    alert_models = [DeviceAlert.model_validate(alert) for alert in alerts]

    return DeviceAlertList(
        data=alert_models,
        total=total,
        unresolved_count=unresolved,
    )


@router.get("/device/{device_id}", response_model=DeviceAlertList)
async def get_device_alerts(
    device_id: str,
    include_resolved: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Récupère les alertes d'un appareil spécifique"""
    alerts, total = AlertService.get_device_alerts(
        db, device_id, include_resolved, limit, offset
    )

    unresolved = sum(1 for a in alerts if not a.is_resolved)

    # Convertir en modèles Pydantic
    alert_models = [DeviceAlert.model_validate(alert) for alert in alerts]

    return DeviceAlertList(
        data=alert_models,
        total=total,
        unresolved_count=unresolved,
    )


@router.patch("/{alert_id}/resolve", response_model=DeviceAlert)
async def resolve_alert(
    alert_id: int,
    db: Session = Depends(get_db),
):
    """Résout une alerte"""
    alert = AlertService.resolve_alert(db, alert_id)

    if not alert:
        raise HTTPException(status_code=404, detail="Alerte non trouvée")

    return DeviceAlert.model_validate(alert)


@router.post("/check-offline")
async def check_offline_devices(
    threshold_minutes: int = Query(30, ge=1, le=1440),
    db: Session = Depends(get_db),
):
    """Vérifie les appareils offline et crée des alertes si nécessaire"""
    count = AlertService.check_offline_devices(db, threshold_minutes)

    return {
        "status": "success",
        "offline_devices_found": count,
        "message": f"{count} appareil(s) offline détecté(s)",
    }


@router.post("/auto-resolve")
async def auto_resolve_alerts(db: Session = Depends(get_db)):
    """Résout automatiquement les alertes qui ne sont plus d'actualité"""
    resolved_count = AlertService.auto_resolve_alerts(db)

    return {
        "status": "success",
        "resolved_count": resolved_count,
        "message": f"{resolved_count} alerte(s) auto-résolue(s)",
    }
