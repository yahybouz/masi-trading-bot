"""
Dépendances FastAPI pour l'authentification et l'autorisation — MASI Trading Bot.

Fournit :
  - ``get_db``          : session SQLAlchemy (générateur)
  - ``get_current_user``: extrait et valide le Bearer token, retourne l'User
  - ``require_role``    : fabrique de dépendances RBAC
"""

import uuid
from collections.abc import Generator
from typing import Annotated

import structlog
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.auth.models import Role, User
from app.auth.security import verify_token
from app.core.config import settings

logger = structlog.get_logger(__name__)

# ── Database session ───────────────────────────────────────────────────────────

def _get_engine():
    """Retourne le moteur SQLAlchemy (importation paresseuse pour éviter les
    imports circulaires au démarrage)."""
    from sqlalchemy import create_engine
    return create_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
    )


def _get_session_factory():
    from sqlalchemy.orm import sessionmaker
    return sessionmaker(autocommit=False, autoflush=False, bind=_get_engine())


def get_db() -> Generator[Session, None, None]:
    """Générateur de session de base de données.

    Usage::

        @router.get("/resource")
        def endpoint(db: Session = Depends(get_db)):
            ...
    """
    SessionLocal = _get_session_factory()
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Schéma Bearer ─────────────────────────────────────────────────────────────

_bearer_scheme = HTTPBearer(auto_error=True)


# ── Dépendances d'authentification ────────────────────────────────────────────

async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials, Security(_bearer_scheme)
    ],
    db: Session = Depends(get_db),
) -> User:
    """Dépendance FastAPI : extrait, valide le JWT et retourne l'utilisateur courant.

    Args:
        credentials: En-tête ``Authorization: Bearer <token>``.
        db:          Session base de données.

    Returns:
        Instance :class:`User` correspondant au token.

    Raises:
        HTTPException 401: Token invalide, expiré ou utilisateur introuvable.
        HTTPException 403: Compte désactivé.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Impossible de valider les identifiants",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = verify_token(credentials.credentials, expected_type="access")
        user_id_str: str | None = payload.get("sub")
        if not user_id_str:
            raise credentials_exception
        user_id = uuid.UUID(user_id_str)
    except (JWTError, ValueError) as exc:
        logger.warning("auth.token_invalid", error=str(exc))
        raise credentials_exception from exc

    user: User | None = db.query(User).filter(User.id == user_id).first()
    if user is None:
        logger.warning("auth.user_not_found", user_id=str(user_id))
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Compte désactivé. Contactez l'administrateur.",
        )

    return user


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Alias de ``get_current_user`` — vérifie explicitement que le compte est actif."""
    return current_user


# ── Fabrique RBAC ─────────────────────────────────────────────────────────────

def require_role(*roles: Role):
    """Fabrique de dépendances RBAC.

    Vérifie que l'utilisateur authentifié possède l'un des rôles autorisés.

    Args:
        *roles: Rôles acceptés (au moins un doit correspondre).

    Returns:
        Dépendance FastAPI qui lève HTTP 403 si le rôle est insuffisant.

    Example::

        @router.post("/orders", dependencies=[Depends(require_role(Role.TRADER, Role.ADMIN))])
        def create_order(...):
            ...
    """
    async def _check_role(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if current_user.role not in roles:
            logger.warning(
                "auth.rbac_denied",
                user_id=str(current_user.id),
                user_role=current_user.role,
                required_roles=[r.value for r in roles],
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Accès refusé. Rôle(s) requis : "
                    f"{', '.join(r.value for r in roles)}. "
                    f"Votre rôle : {current_user.role.value}."
                ),
            )
        return current_user

    return _check_role
