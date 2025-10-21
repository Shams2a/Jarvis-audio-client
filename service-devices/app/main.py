"""
Service Devices - Gestion des appareils IoT (micro, enceinte)
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
import asyncio

from .config import settings
from .database import init_db, SessionLocal
from .routes import devices_router, pairing_router, health_router
from .routes.alerts import router as alerts_router
from .routes.activity import router as activity_router
from .routes.pairing_ws import router as pairing_ws_router
from .routes.audio_groups import router as audio_groups_router
from .services.alert_service import AlertService

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Création de l'application FastAPI
app = FastAPI(
    title="Jarvis Devices Service",
    description="Service de gestion des appareils IoT (microphones, enceintes)",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def monitor_devices_task():
    """Tâche périodique pour surveiller les appareils"""
    while True:
        try:
            await asyncio.sleep(300)  # Toutes les 5 minutes

            db = SessionLocal()
            try:
                # Vérifier les appareils offline
                AlertService.check_offline_devices(
                    db, settings.offline_alert_threshold_minutes
                )

                # Auto-résoudre les alertes obsolètes
                AlertService.auto_resolve_alerts(db)

                logger.debug("✅ Surveillance périodique des appareils effectuée")
            finally:
                db.close()

        except Exception as e:
            logger.error(f"❌ Erreur surveillance périodique: {e}")


@app.on_event("startup")
async def startup_event():
    """Événement de démarrage"""
    logger.info("🚀 Démarrage du service Devices...")

    # Initialiser la base de données
    init_db()

    # Lancer la tâche de surveillance périodique
    asyncio.create_task(monitor_devices_task())
    logger.info("📡 Surveillance périodique des appareils démarrée")

    logger.info(f"✅ Service Devices démarré sur le port {settings.service_port}")
    logger.info(f"📊 Base de données: {settings.database_url}")


@app.on_event("shutdown")
async def shutdown_event():
    """Événement d'arrêt"""
    logger.info("🛑 Arrêt du service Devices...")


# Enregistrement des routes
app.include_router(health_router)
app.include_router(devices_router)
app.include_router(pairing_router)
app.include_router(pairing_ws_router)  # WebSocket pairing
app.include_router(audio_groups_router)  # Multi-room audio
app.include_router(alerts_router)
app.include_router(activity_router)


@app.get("/")
async def root():
    """Route racine"""
    return {
        "service": "service-devices",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "health": "/health",
            "devices": "/api/devices",
            "pairing": "/api/pairing",
            "alerts": "/api/alerts",
            "activity": "/api/activity",
        }
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.service_port,
        reload=True
    )
