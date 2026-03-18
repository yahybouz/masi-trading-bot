"""
Modèles SQLAlchemy pour l'authentification — MASI Trading Bot.

Tables :
  - users       : comptes utilisateurs avec RBAC
  - audit_logs  : journal d'audit des événements de sécurité

Note : Ce module utilise la Base déclarative partagée définie dans
``app.models.base`` afin que toutes les tables soient enregistrées sur
le même MetaData et soient visibles par Alembic.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

# Utilisation de la Base partagée — NE PAS créer une seconde DeclarativeBase.
from app.models.base import Base  # noqa: E402


# ── RBAC — Rôles disponibles ───────────────────────────────────────────────────

class Role(str, enum.Enum):
    """Rôles RBAC du système MASI Trading Bot.

    - ADMIN    : accès complet, gestion des utilisateurs
    - TRADER   : peut lancer/arrêter des stratégies et passer des ordres
    - ANALYST  : lecture des données et signaux, pas d'ordres
    - VIEWER   : lecture seule du dashboard
    - API_BOT  : compte service pour intégrations machine-to-machine
    """

    ADMIN = "ADMIN"
    TRADER = "TRADER"
    ANALYST = "ANALYST"
    VIEWER = "VIEWER"
    API_BOT = "API_BOT"


# ── User ───────────────────────────────────────────────────────────────────────

class User(Base):
    """Modèle utilisateur principal.

    Les champs sensibles (ex. clé API externe) sont stockés chiffrés AES-256
    via les helpers :func:`app.auth.security.encrypt_field` /
    :func:`app.auth.security.decrypt_field`.
    """

    __tablename__ = "users"

    # ── Identité ──────────────────────────────────────────
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
        nullable=False,
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
        comment="Adresse e-mail (identifiant unique)",
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Mot de passe haché bcrypt",
    )

    # ── RBAC ──────────────────────────────────────────────
    role: Mapped[Role] = mapped_column(
        Enum(Role, name="user_role"),
        nullable=False,
        default=Role.VIEWER,
        comment="Rôle RBAC de l'utilisateur",
    )

    # ── État ──────────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        comment="Compte actif / désactivé",
    )

    # ── Timestamps ────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="Date de création du compte",
    )
    last_login: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Dernière connexion réussie",
    )

    # ── Champs chiffrés AES-256 ───────────────────────────
    # Stocker ici des données sensibles liées à l'utilisateur (ex. clé API broker).
    # La valeur en DB est le ciphertext base64 produit par encrypt_field().
    encrypted_api_key: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Clé API broker — chiffrée AES-256-GCM",
    )
    encrypted_api_secret: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Secret API broker — chiffré AES-256-GCM",
    )

    # ── Relations ─────────────────────────────────────────
    audit_logs: Mapped[list["AuditLog"]] = relationship(
        "AuditLog",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    # ── Helpers ───────────────────────────────────────────
    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r} role={self.role}>"


# ── AuditLog ───────────────────────────────────────────────────────────────────

class AuditLog(Base):
    """Journal d'audit des événements de sécurité et d'accès.

    Chaque ligne est immuable : aucune mise à jour n'est autorisée en production.
    """

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
        index=True,
    )

    # ── Qui ───────────────────────────────────────────────
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Utilisateur concerné (NULL si non authentifié)",
    )

    # ── Quoi ──────────────────────────────────────────────
    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Type d'événement : LOGIN, LOGOUT, ACTION, SECURITY_EVENT…",
    )
    action: Mapped[Optional[str]] = mapped_column(
        String(128),
        nullable=True,
        comment="Action effectuée (ex. CREATE_ORDER)",
    )
    resource: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Ressource ciblée (ex. /api/orders/42)",
    )
    details: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Détails JSON sérialisés de l'événement",
    )

    # ── Contexte réseau ───────────────────────────────────
    ip_address: Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True,
        comment="Adresse IP source (IPv4 ou IPv6)",
    )
    success: Mapped[Optional[bool]] = mapped_column(
        Boolean,
        nullable=True,
        comment="Indique si l'action a réussi",
    )

    # ── Timestamp ─────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
        comment="Horodatage de l'événement",
    )

    # ── Relations ─────────────────────────────────────────
    user: Mapped[Optional["User"]] = relationship(
        "User",
        back_populates="audit_logs",
    )

    def __repr__(self) -> str:
        return (
            f"<AuditLog id={self.id} user_id={self.user_id} "
            f"event={self.event_type!r} at={self.created_at}>"
        )
