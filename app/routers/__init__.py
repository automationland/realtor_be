"""Routers"""

# Import all routers for easy access
from .auth import router as auth
from .chat import router as chat
from .listings import router as listings
from .admin import router as admin
from .schedule import router as schedule
from .data_management import router as data_management

__all__ = ["auth", "chat", "listings", "admin", "schedule", "data_management"]
