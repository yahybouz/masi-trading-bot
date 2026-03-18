"""
Routeur d'authentification — MASI Trading Bot.

Endpoints :
  POST /auth/register  — Créer un compte
  POST /auth/login     — Obtenir access_token + refresh_token
  POST /auth/refresh   — Renouveler l'access_token
  POST /auth/logout    — Invalider la session (audit)
  GET  /auth/me        — Profil de l'utilisateur courant
  PUT  /auth/me        — Mettre à jour le profil
"""

from datetime import datetime, timezone
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from jose import JWTError
from sqlalchemy.orm import Session

from app.auth.audit import AuditLogger
from app.auth.dependencies import get_current_user, get_db
from app.auth.models import Role, User
from app.auth.schemas import Token, TokenRefresh, UserCreate, UserLogin, UserResponse, UserUpdate
from app.auth.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
    verify_token,
)
from app.core.config import settings

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Helpers ────────────────────────────────────────────────────────────────────

def _get_client_ip(request: Request) -> str:
    """Extrait l'adresse IP réelle du client (en tenant compte des proxys)."""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


def _build_token_response(user: User) -> Token:
    """Crée la paire (access_token, refresh_token) pour un utilisateur."""
    token_data = {"sub": str(user.id), "role": user.role.value}
    access_token = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data=token_data)
    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un nouveau compte utilisateur",
)
async def register(
    payload: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Inscrit un nouvel utilisateur.

    - Vérifie que l'e-mail n'est pas déjà utilisé.
    - Hache le mot de passe avec bcrypt.
    - Le premier utilisateur enregistré reçoit automatiquement le rôle ADMIN.
    """
    # Vérifier l'unicité de l'e-mail
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Un compte existe déjà pour l'adresse {payload.email}.",
        )

    # Premier utilisateur → ADMIN automatiquement
    role = payload.role
    if db.query(User).count() == 0:
        role = Role.ADMIN
        logger.info("auth.first_user_admin", email=payload.email)

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.flush()

    audit = AuditLogger(db)
    audit.log_action(
        user_id=user.id,
        action="REGISTER",
        resource="/auth/register",
        ip=_get_client_ip(request),
        success=True,
    )
    db.commit()
    db.refresh(user)

    logger.info("auth.registered", user_id=str(user.id), email=user.email, role=role)
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=Token,
    summary="Authentification — retourne access_token + refresh_token",
)
async def login(
    payload: UserLogin,
    request: Request,
    db: Session = Depends(get_db),
) -> Token:
    """Authentifie un utilisateur et retourne une paire de tokens JWT.

    En cas d'échec (email inconnu ou mot de passe incorrect), retourne toujours
    HTTP 401 avec un message générique pour ne pas divulguer d'information.
    """
    ip = _get_client_ip(request)
    audit = AuditLogger(db)
    _generic_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Identifiants incorrects.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user: User | None = db.query(User).filter(User.email == payload.email).first()

    if user is None or not verify_password(payload.password, user.hashed_password):
        audit.log_login(
            user_id=user.id if user else None,
            ip=ip,
            success=False,
            details={"email": payload.email, "reason": "bad_credentials"},
        )
        db.commit()
        logger.warning("auth.login_failed", email=payload.email, ip=ip)
        raise _generic_error

    if not user.is_active:
        audit.log_login(user_id=user.id, ip=ip, success=False,
                        details={"reason": "account_disabled"})
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Compte désactivé. Contactez l'administrateur.",
        )

    # Mise à jour last_login
    user.last_login = datetime.now(timezone.utc)
    audit.log_login(user_id=user.id, ip=ip, success=True)
    db.commit()

    logger.info("auth.login_success", user_id=str(user.id), ip=ip)
    return _build_token_response(user)


@router.post(
    "/refresh",
    response_model=Token,
    summary="Renouveler l'access_token via le refresh_token",
)
async def refresh_token(
    payload: TokenRefresh,
    db: Session = Depends(get_db),
) -> Token:
    """Échange un refresh_token valide contre une nouvelle paire de tokens."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Refresh token invalide ou expiré.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        token_payload = verify_token(payload.refresh_token, expected_type="refresh")
    except JWTError as exc:
        logger.warning("auth.refresh_failed", error=str(exc))
        raise credentials_exception from exc

    import uuid as _uuid
    try:
        user_id = _uuid.UUID(token_payload["sub"])
    except (KeyError, ValueError) as exc:
        raise credentials_exception from exc

    user: User | None = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise credentials_exception

    logger.info("auth.token_refreshed", user_id=str(user.id))
    return _build_token_response(user)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Déconnexion (audit uniquement, tokens JWT stateless)",
)
async def logout(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> None:
    """Enregistre la déconnexion dans l'audit.

    Note : les JWT sont stateless — pour une invalidation immédiate,
    implémentez une liste noire Redis (token_blacklist).
    """
    audit = AuditLogger(db)
    audit.log_logout(user_id=current_user.id, ip=_get_client_ip(request))
    db.commit()
    logger.info("auth.logout", user_id=str(current_user.id))


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Profil de l'utilisateur authentifié",
)
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    """Retourne le profil de l'utilisateur courant."""
    return UserResponse.model_validate(current_user)


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Mettre à jour le profil de l'utilisateur authentifié",
)
async def update_me(
    payload: UserUpdate,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> UserResponse:
    """Met à jour l'e-mail et/ou le mot de passe de l'utilisateur courant."""
    audit = AuditLogger(db)
    changed_fields: list[str] = []

    if payload.email and payload.email != current_user.email:
        # Vérifier l'unicité du nouvel e-mail
        conflict = db.query(User).filter(
            User.email == payload.email, User.id != current_user.id
        ).first()
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cette adresse e-mail est déjà utilisée.",
            )
        current_user.email = payload.email
        changed_fields.append("email")

    if payload.password:
        current_user.hashed_password = hash_password(payload.password)
        changed_fields.append("password")

    if changed_fields:
        audit.log_action(
            user_id=current_user.id,
            action="UPDATE_PROFILE",
            resource="/auth/me",
            ip=_get_client_ip(request),
            success=True,
            details={"fields": changed_fields},
        )
        db.commit()
        db.refresh(current_user)
        logger.info("auth.profile_updated", user_id=str(current_user.id), fields=changed_fields)

    return UserResponse.model_validate(current_user)
