"""Migration initiale — tables users et audit_logs.

Revision ID: 0001_initial_auth
Revises:
Create Date: 2026-03-18

Crée les tables :
  - users      : comptes utilisateurs avec RBAC
  - audit_logs : journal d'audit des événements de sécurité

Pour appliquer :
    alembic upgrade head

Pour annuler :
    alembic downgrade -1
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# ── Revision identifiers ───────────────────────────────────────────────────────

revision: str = "0001_initial_auth"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ══════════════════════════════════════════════════════════════════════════════
# Upgrade
# ══════════════════════════════════════════════════════════════════════════════

def upgrade() -> None:
    """Crée les tables users et audit_logs."""

    # ── Enum user_role ────────────────────────────────────────────────────────
    user_role_enum = postgresql.ENUM(
        "ADMIN", "TRADER", "ANALYST", "VIEWER", "API_BOT",
        name="user_role",
        create_type=True,
    )
    user_role_enum.create(op.get_bind(), checkfirst=True)

    # ── Table users ───────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
            comment="Identifiant unique UUID v4",
        ),
        sa.Column(
            "email",
            sa.String(255),
            nullable=False,
            comment="Adresse e-mail (identifiant unique)",
        ),
        sa.Column(
            "hashed_password",
            sa.String(255),
            nullable=False,
            comment="Mot de passe haché bcrypt",
        ),
        sa.Column(
            "role",
            postgresql.ENUM(
                "ADMIN", "TRADER", "ANALYST", "VIEWER", "API_BOT",
                name="user_role",
                create_type=False,
            ),
            nullable=False,
            server_default="VIEWER",
            comment="Rôle RBAC de l'utilisateur",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
            comment="Compte actif / désactivé",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
            comment="Date de création du compte",
        ),
        sa.Column(
            "last_login",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Dernière connexion réussie",
        ),
        sa.Column(
            "encrypted_api_key",
            sa.Text(),
            nullable=True,
            comment="Clé API broker — chiffrée AES-256-GCM",
        ),
        sa.Column(
            "encrypted_api_secret",
            sa.Text(),
            nullable=True,
            comment="Secret API broker — chiffré AES-256-GCM",
        ),
    )

    # Index sur email (unicité + recherche rapide)
    op.create_index("ix_users_id", "users", ["id"], unique=False)
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # ── Table audit_logs ──────────────────────────────────────────────────────
    op.create_table(
        "audit_logs",
        sa.Column(
            "id",
            sa.Integer(),
            primary_key=True,
            autoincrement=True,
            nullable=False,
            comment="Identifiant auto-incrémenté",
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
            comment="Utilisateur concerné (NULL si non authentifié)",
        ),
        sa.Column(
            "event_type",
            sa.String(64),
            nullable=False,
            comment="Type d'événement : LOGIN, LOGOUT, ACTION, SECURITY_EVENT…",
        ),
        sa.Column(
            "action",
            sa.String(128),
            nullable=True,
            comment="Action effectuée (ex. CREATE_ORDER)",
        ),
        sa.Column(
            "resource",
            sa.String(255),
            nullable=True,
            comment="Ressource ciblée (ex. /api/orders/42)",
        ),
        sa.Column(
            "details",
            sa.Text(),
            nullable=True,
            comment="Détails JSON sérialisés de l'événement",
        ),
        sa.Column(
            "ip_address",
            sa.String(45),
            nullable=True,
            comment="Adresse IP source (IPv4 ou IPv6)",
        ),
        sa.Column(
            "success",
            sa.Boolean(),
            nullable=True,
            comment="Indique si l'action a réussi",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
            comment="Horodatage de l'événement",
        ),
    )

    # Index pour les requêtes d'audit fréquentes
    op.create_index("ix_audit_logs_id", "audit_logs", ["id"], unique=False)
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"], unique=False)
    op.create_index("ix_audit_logs_event_type", "audit_logs", ["event_type"], unique=False)
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"], unique=False)


# ══════════════════════════════════════════════════════════════════════════════
# Downgrade
# ══════════════════════════════════════════════════════════════════════════════

def downgrade() -> None:
    """Supprime les tables audit_logs et users (dans l'ordre des FK)."""

    # Supprimer les index audit_logs
    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_index("ix_audit_logs_event_type", table_name="audit_logs")
    op.drop_index("ix_audit_logs_user_id", table_name="audit_logs")
    op.drop_index("ix_audit_logs_id", table_name="audit_logs")
    op.drop_table("audit_logs")

    # Supprimer les index users
    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")

    # Supprimer l'enum
    user_role_enum = postgresql.ENUM(name="user_role", create_type=False)
    user_role_enum.drop(op.get_bind(), checkfirst=True)
