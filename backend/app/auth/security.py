"""
Fonctions cryptographiques — MASI Trading Bot.

Ce module centralise TOUTES les opérations de sécurité :
  - Hachage / vérification de mots de passe (bcrypt)
  - Création / vérification de JWT (access + refresh)
  - Chiffrement / déchiffrement AES-256-GCM de champs sensibles

Aucun secret n'est codé en dur : tout est lu depuis `app.core.config.settings`.
"""

import base64
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

# ── Contexte bcrypt ────────────────────────────────────────────────────────────

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── Constantes JWT ────────────────────────────────────────────────────────────

_ALGORITHM: str = settings.JWT_ALGORITHM
_ACCESS_EXPIRE_MINUTES: int = settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
_REFRESH_EXPIRE_DAYS: int = settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS

# ── Clé AES-256 ───────────────────────────────────────────────────────────────
# La clé doit être fournie en base64url (32 octets → 43 chars base64).
# Variable d'env : FIELD_ENCRYPTION_KEY
# En l'absence de la variable, une clé éphémère est générée (dev uniquement).

def _load_encryption_key() -> bytes:
    """Charge et valide la clé AES-256 depuis les settings / env.

    Returns:
        32 octets de clé AES-256.

    Raises:
        ValueError: si la clé est absente en production ou mal formée.
    """
    raw: str = getattr(settings, "FIELD_ENCRYPTION_KEY", "")
    if not raw:
        if getattr(settings, "APP_ENV", "development") == "production":
            raise ValueError(
                "FIELD_ENCRYPTION_KEY est obligatoire en production. "
                "Générez une clé avec : python -c \"import secrets,base64;"
                "print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())\""
            )
        # Dev/test : clé éphémère (non persistée, réinitialisée à chaque démarrage)
        return os.urandom(32)

    try:
        key = base64.urlsafe_b64decode(raw + "==")  # padding tolérant
    except Exception as exc:
        raise ValueError(
            f"FIELD_ENCRYPTION_KEY invalide (base64url attendu) : {exc}"
        ) from exc

    if len(key) != 32:
        raise ValueError(
            f"FIELD_ENCRYPTION_KEY doit représenter exactement 32 octets, "
            f"obtenu : {len(key)}"
        )
    return key


_AES_KEY: bytes = _load_encryption_key()


# ══════════════════════════════════════════════════════════════════════════════
# Mots de passe
# ══════════════════════════════════════════════════════════════════════════════

def hash_password(password: str) -> str:
    """Hache un mot de passe en clair avec bcrypt.

    Args:
        password: Mot de passe en clair.

    Returns:
        Hash bcrypt à stocker en base de données.
    """
    return _pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Vérifie qu'un mot de passe en clair correspond à son hash bcrypt.

    Args:
        plain_password:  Mot de passe fourni par l'utilisateur.
        hashed_password: Hash stocké en base de données.

    Returns:
        True si le mot de passe est correct, False sinon.
    """
    return _pwd_context.verify(plain_password, hashed_password)


# ══════════════════════════════════════════════════════════════════════════════
# JWT
# ══════════════════════════════════════════════════════════════════════════════

def create_access_token(
    data: dict[str, Any],
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Crée un JWT d'accès (courte durée).

    Args:
        data:          Payload à inclure dans le token (doit contenir ``sub``).
        expires_delta: Durée de validité personnalisée. Si None, utilise
                       ``JWT_ACCESS_TOKEN_EXPIRE_MINUTES`` des settings.

    Returns:
        Token JWT signé (str).
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta if expires_delta is not None
        else timedelta(minutes=_ACCESS_EXPIRE_MINUTES)
    )
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "access",
    })
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=_ALGORITHM)


def create_refresh_token(data: dict[str, Any]) -> str:
    """Crée un JWT de renouvellement (longue durée).

    Args:
        data: Payload à inclure dans le token (doit contenir ``sub``).

    Returns:
        Token JWT signé (str).
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=_REFRESH_EXPIRE_DAYS)
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "refresh",
    })
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=_ALGORITHM)


def verify_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """Décode et valide un JWT.

    Args:
        token:         Token JWT à vérifier.
        expected_type: Type attendu (``"access"`` ou ``"refresh"``).

    Returns:
        Payload décodé du token.

    Raises:
        JWTError: Si le token est invalide, expiré ou du mauvais type.
    """
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[_ALGORITHM],
        )
    except JWTError as exc:
        raise JWTError(f"Token invalide ou expiré : {exc}") from exc

    token_type = payload.get("type")
    if token_type != expected_type:
        raise JWTError(
            f"Type de token incorrect : attendu '{expected_type}', "
            f"reçu '{token_type}'"
        )

    if not payload.get("sub"):
        raise JWTError("Token sans sujet (sub manquant)")

    return payload


# ══════════════════════════════════════════════════════════════════════════════
# Chiffrement AES-256-GCM
# ══════════════════════════════════════════════════════════════════════════════

def encrypt_field(value: str) -> str:
    """Chiffre une valeur sensible avec AES-256-GCM.

    Un nonce de 12 octets aléatoires est préfixé au ciphertext.
    Le résultat est encodé en base64url pour être stocké en DB.

    Args:
        value: Valeur en clair à chiffrer.

    Returns:
        Chaîne base64url ``nonce || ciphertext || tag`` (tous concaténés par AESGCM).
    """
    aesgcm = AESGCM(_AES_KEY)
    nonce = os.urandom(12)  # 96 bits, recommandé pour GCM
    ciphertext = aesgcm.encrypt(nonce, value.encode("utf-8"), associated_data=None)
    blob = nonce + ciphertext  # nonce(12) + ciphertext + tag(16)
    return base64.urlsafe_b64encode(blob).decode("ascii")


def decrypt_field(encrypted: str) -> str:
    """Déchiffre une valeur chiffrée par :func:`encrypt_field`.

    Args:
        encrypted: Chaîne base64url produite par encrypt_field.

    Returns:
        Valeur en clair originale.

    Raises:
        ValueError: Si le blob est trop court ou si le déchiffrement échoue
                    (clé incorrecte, données corrompues).
    """
    try:
        blob = base64.urlsafe_b64decode(encrypted + "==")
    except Exception as exc:
        raise ValueError(f"Format de chiffrement invalide (base64url) : {exc}") from exc

    if len(blob) < 12 + 16:  # nonce(12) + tag(16) minimum
        raise ValueError("Blob chiffré trop court")

    nonce = blob[:12]
    ciphertext = blob[12:]
    aesgcm = AESGCM(_AES_KEY)
    try:
        plaintext = aesgcm.decrypt(nonce, ciphertext, associated_data=None)
    except Exception as exc:
        raise ValueError(
            "Déchiffrement échoué : clé incorrecte ou données corrompues"
        ) from exc
    return plaintext.decode("utf-8")
