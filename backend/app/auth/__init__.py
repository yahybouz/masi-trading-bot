"""
Module d'authentification et de sécurité — MASI Trading Bot.

Expose les composants principaux pour une importation simplifiée.
"""

from app.auth.models import User, Role, AuditLog
from app.auth.schemas import (
    UserCreate,
    UserLogin,
    UserResponse,
    Token,
    TokenRefresh,
)
from app.auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_token,
    encrypt_field,
    decrypt_field,
)
from app.auth.dependencies import get_current_user, require_role, get_db
from app.auth.router import router as auth_router
from app.auth.audit import AuditLogger

__all__ = [
    # Models
    "User",
    "Role",
    "AuditLog",
    # Schemas
    "UserCreate",
    "UserLogin",
    "UserResponse",
    "Token",
    "TokenRefresh",
    # Security
    "hash_password",
    "verify_password",
    "create_access_token",
    "create_refresh_token",
    "verify_token",
    "encrypt_field",
    "decrypt_field",
    # Dependencies
    "get_current_user",
    "require_role",
    "get_db",
    # Router
    "auth_router",
    # Audit
    "AuditLogger",
]
