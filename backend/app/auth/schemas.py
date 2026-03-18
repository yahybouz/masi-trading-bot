"""
Schémas Pydantic pour l'authentification — MASI Trading Bot.

Ces schémas valident et sérialisent les données échangées avec les endpoints
/auth/*.  Ils séparent strictement les données d'entrée (Create/Login) des
données de sortie (Response) afin de ne jamais exposer les champs sensibles.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.auth.models import Role


# ── Constantes de validation ───────────────────────────────────────────────────

_PASSWORD_MIN_LEN = 8
_PASSWORD_MAX_LEN = 128


# ── User ───────────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    """Données requises pour créer un nouveau compte utilisateur."""

    email: EmailStr = Field(
        ...,
        description="Adresse e-mail unique (identifiant)",
        examples=["trader@masi-bot.ai"],
    )
    password: str = Field(
        ...,
        min_length=_PASSWORD_MIN_LEN,
        max_length=_PASSWORD_MAX_LEN,
        description=(
            f"Mot de passe ({_PASSWORD_MIN_LEN}–{_PASSWORD_MAX_LEN} caractères). "
            "Doit contenir au moins une majuscule, une minuscule, un chiffre "
            "et un caractère spécial."
        ),
    )
    role: Role = Field(
        default=Role.VIEWER,
        description="Rôle RBAC initial (par défaut : VIEWER)",
    )

    @field_validator("password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        """Applique les règles de complexité du mot de passe."""
        errors: list[str] = []
        if not any(c.isupper() for c in v):
            errors.append("au moins une majuscule")
        if not any(c.islower() for c in v):
            errors.append("au moins une minuscule")
        if not any(c.isdigit() for c in v):
            errors.append("au moins un chiffre")
        special = set("!@#$%^&*()-_=+[]{}|;:',.<>?/`~")
        if not any(c in special for c in v):
            errors.append("au moins un caractère spécial (!@#$%…)")
        if errors:
            raise ValueError(
                "Le mot de passe doit contenir : " + ", ".join(errors)
            )
        return v

    model_config = {"json_schema_extra": {"example": {
        "email": "admin@masi-bot.ai",
        "password": "S3cur3P@ss!",
        "role": "TRADER",
    }}}


class UserLogin(BaseModel):
    """Identifiants de connexion."""

    email: EmailStr = Field(..., description="Adresse e-mail du compte")
    password: str = Field(..., description="Mot de passe en clair")

    model_config = {"json_schema_extra": {"example": {
        "email": "trader@masi-bot.ai",
        "password": "S3cur3P@ss!",
    }}}


class UserResponse(BaseModel):
    """Représentation publique d'un utilisateur (sans données sensibles)."""

    id: uuid.UUID
    email: EmailStr
    role: Role
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    """Champs modifiables par l'utilisateur sur son propre profil."""

    email: Optional[EmailStr] = Field(None, description="Nouvelle adresse e-mail")
    password: Optional[str] = Field(
        None,
        min_length=_PASSWORD_MIN_LEN,
        max_length=_PASSWORD_MAX_LEN,
        description="Nouveau mot de passe",
    )

    @field_validator("password")
    @classmethod
    def password_complexity(cls, v: Optional[str]) -> Optional[str]:
        """Vérifie la complexité si un mot de passe est fourni."""
        if v is None:
            return v
        errors: list[str] = []
        if not any(c.isupper() for c in v):
            errors.append("au moins une majuscule")
        if not any(c.islower() for c in v):
            errors.append("au moins une minuscule")
        if not any(c.isdigit() for c in v):
            errors.append("au moins un chiffre")
        special = set("!@#$%^&*()-_=+[]{}|;:',.<>?/`~")
        if not any(c in special for c in v):
            errors.append("au moins un caractère spécial")
        if errors:
            raise ValueError(
                "Le mot de passe doit contenir : " + ", ".join(errors)
            )
        return v


# ── Tokens ─────────────────────────────────────────────────────────────────────

class Token(BaseModel):
    """Réponse après authentification réussie."""

    access_token: str = Field(..., description="JWT d'accès (courte durée)")
    refresh_token: str = Field(..., description="Token de renouvellement (longue durée)")
    token_type: str = Field(default="bearer", description="Type de token")
    expires_in: int = Field(..., description="Durée de vie du token d'accès (secondes)")

    model_config = {"json_schema_extra": {"example": {
        "access_token": "eyJhbGci...",
        "refresh_token": "eyJhbGci...",
        "token_type": "bearer",
        "expires_in": 1800,
    }}}


class TokenRefresh(BaseModel):
    """Corps de requête pour renouveler un access_token."""

    refresh_token: str = Field(..., description="Token de renouvellement valide")

    model_config = {"json_schema_extra": {"example": {
        "refresh_token": "eyJhbGci...",
    }}}


class TokenData(BaseModel):
    """Contenu décodé d'un JWT (usage interne)."""

    sub: str  # user_id (UUID str)
    role: Optional[str] = None
    type: Optional[str] = None  # "access" | "refresh"
