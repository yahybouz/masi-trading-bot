"""
Journal d'audit — MASI Trading Bot.

La classe :class:`AuditLogger` centralise l'écriture des événements de sécurité
dans la table ``audit_logs``.  Elle accepte une session SQLAlchemy en injection
de dépendances (compatible FastAPI) et peut aussi être utilisée directement
dans des tâches Celery ou des scripts.
"""

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import structlog
from sqlalchemy.orm import Session

from app.auth.models import AuditLog

logger = structlog.get_logger(__name__)


class AuditLogger:
    """Enregistreur d'événements d'audit.

    Args:
        db: Session SQLAlchemy active.  Doit être gérée par l'appelant
            (commit / rollback / close).
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    # ── Méthodes publiques ────────────────────────────────────────────────────

    def log_login(
        self,
        *,
        user_id: Optional[uuid.UUID],
        ip: Optional[str],
        success: bool,
        details: Optional[dict[str, Any]] = None,
    ) -> AuditLog:
        """Enregistre une tentative de connexion (réussie ou échouée).

        Args:
            user_id: UUID de l'utilisateur concerné (None si inconnu).
            ip:      Adresse IP source.
            success: True si la connexion a réussi, False sinon.
            details: Informations complémentaires facultatives.

        Returns:
            L'instance :class:`AuditLog` persistée.
        """
        return self._write(
            user_id=user_id,
            event_type="LOGIN",
            action="AUTHENTICATE",
            resource="/auth/login",
            ip_address=ip,
            success=success,
            details=details,
        )

    def log_action(
        self,
        *,
        user_id: uuid.UUID,
        action: str,
        resource: str,
        ip: Optional[str] = None,
        success: bool = True,
        details: Optional[dict[str, Any]] = None,
    ) -> AuditLog:
        """Enregistre une action utilisateur sur une ressource.

        Args:
            user_id:  UUID de l'utilisateur qui effectue l'action.
            action:   Verb décrivant l'action (ex. ``CREATE_ORDER``).
            resource: Ressource ciblée (ex. ``/api/orders/42``).
            ip:       Adresse IP source (facultatif).
            success:  Résultat de l'action.
            details:  Contexte supplémentaire (payload, IDs, etc.).

        Returns:
            L'instance :class:`AuditLog` persistée.
        """
        return self._write(
            user_id=user_id,
            event_type="ACTION",
            action=action,
            resource=resource,
            ip_address=ip,
            success=success,
            details=details,
        )

    def log_security_event(
        self,
        *,
        event_type: str,
        details: dict[str, Any],
        user_id: Optional[uuid.UUID] = None,
        ip: Optional[str] = None,
    ) -> AuditLog:
        """Enregistre un événement de sécurité (brute-force, RBAC refusé, etc.).

        Args:
            event_type: Identifiant de l'événement (ex. ``BRUTE_FORCE``,
                        ``RBAC_DENIED``, ``TOKEN_REVOKED``).
            details:    Dictionnaire de contexte sérialisé en JSON.
            user_id:    UUID de l'utilisateur concerné (facultatif).
            ip:         Adresse IP source (facultatif).

        Returns:
            L'instance :class:`AuditLog` persistée.
        """
        return self._write(
            user_id=user_id,
            event_type=event_type,
            action="SECURITY_EVENT",
            resource=None,
            ip_address=ip,
            success=False,
            details=details,
        )

    def log_logout(
        self,
        *,
        user_id: uuid.UUID,
        ip: Optional[str] = None,
    ) -> AuditLog:
        """Enregistre une déconnexion explicite.

        Args:
            user_id: UUID de l'utilisateur.
            ip:      Adresse IP source.

        Returns:
            L'instance :class:`AuditLog` persistée.
        """
        return self._write(
            user_id=user_id,
            event_type="LOGOUT",
            action="LOGOUT",
            resource="/auth/logout",
            ip_address=ip,
            success=True,
            details=None,
        )

    # ── Méthode privée ────────────────────────────────────────────────────────

    def _write(
        self,
        *,
        user_id: Optional[uuid.UUID],
        event_type: str,
        action: Optional[str],
        resource: Optional[str],
        ip_address: Optional[str],
        success: Optional[bool],
        details: Optional[dict[str, Any]],
    ) -> AuditLog:
        """Persiste une ligne dans ``audit_logs``.

        Les erreurs de persistance sont loguées mais ne propagent pas
        d'exception pour ne pas bloquer le flux métier principal.

        Returns:
            L'instance :class:`AuditLog` (flush mais pas encore commitée).
        """
        details_json: Optional[str] = None
        if details:
            try:
                details_json = json.dumps(details, default=str, ensure_ascii=False)
            except (TypeError, ValueError) as exc:
                logger.warning("audit.serialization_error", error=str(exc))
                details_json = json.dumps({"error": "serialization_failed"})

        entry = AuditLog(
            user_id=user_id,
            event_type=event_type,
            action=action,
            resource=resource,
            ip_address=ip_address,
            success=success,
            details=details_json,
            created_at=datetime.now(timezone.utc),
        )

        try:
            self._db.add(entry)
            self._db.flush()  # Obtenir l'id sans commit (laissé à l'appelant)
            logger.info(
                "audit.logged",
                event_type=event_type,
                user_id=str(user_id) if user_id else None,
                success=success,
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("audit.write_failed", error=str(exc))
            self._db.rollback()

        return entry
