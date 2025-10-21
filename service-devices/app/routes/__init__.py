from .devices import router as devices_router
from .pairing import router as pairing_router
from .health import router as health_router

__all__ = ["devices_router", "pairing_router", "health_router"]
