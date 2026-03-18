"""
Tests unitaires — Module Auth & Security — MASI Trading Bot.

Couvre :
  - hash_password / verify_password
  - create_access_token / create_refresh_token / verify_token
  - encrypt_field / decrypt_field
  - RBAC (require_role)
  - Schémas Pydantic (UserCreate, UserLogin, Token, TokenRefresh)

Objectif couverture : > 80 %

Pour exécuter :
    cd backend
    pytest tests/unit/test_auth.py -v --cov=app.auth --cov=app.core.rate_limiter --cov-report=term-missing
"""

import base64
import os
import uuid
from datetime import timedelta
from typing import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from jose import JWTError

# ── Configuration d'environnement pour les tests ──────────────────────────────
# Forcer une clé de chiffrement stable pour les tests

_TEST_KEY = base64.urlsafe_b64encode(b"a" * 32).decode()
os.environ.setdefault("FIELD_ENCRYPTION_KEY", _TEST_KEY)
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-jwt-key-for-unit-tests-only")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("APP_ENV", "test")

# ── Imports après configuration des env vars ─────────────────────────────────

from app.auth.security import (  # noqa: E402
    create_access_token,
    create_refresh_token,
    decrypt_field,
    encrypt_field,
    hash_password,
    verify_password,
    verify_token,
)
from app.auth.models import Role  # noqa: E402
from app.auth.schemas import (  # noqa: E402
    Token,
    TokenRefresh,
    UserCreate,
    UserLogin,
    UserResponse,
)


# ══════════════════════════════════════════════════════════════════════════════
# hash_password / verify_password
# ══════════════════════════════════════════════════════════════════════════════

class TestPasswordHashing:
    """Tests de hachage et vérification des mots de passe."""

    def test_hash_password_returns_string(self):
        """hash_password retourne une chaîne non vide."""
        result = hash_password("MyP@ssw0rd!")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_hash_password_is_bcrypt(self):
        """hash_password utilise bcrypt (commence par $2b$)."""
        result = hash_password("MyP@ssw0rd!")
        assert result.startswith("$2b$") or result.startswith("$2a$")

    def test_hash_password_different_hashes(self):
        """Deux appels avec le même mot de passe génèrent des hashes différents (sel)."""
        h1 = hash_password("MyP@ssw0rd!")
        h2 = hash_password("MyP@ssw0rd!")
        assert h1 != h2

    def test_verify_password_correct(self):
        """verify_password retourne True pour un mot de passe correct."""
        password = "S3cur3P@ss!"
        hashed = hash_password(password)
        assert verify_password(password, hashed) is True

    def test_verify_password_incorrect(self):
        """verify_password retourne False pour un mot de passe incorrect."""
        hashed = hash_password("CorrectP@ss1!")
        assert verify_password("WrongP@ss1!", hashed) is False

    def test_verify_password_empty(self):
        """verify_password retourne False pour un mot de passe vide."""
        hashed = hash_password("S3cur3P@ss!")
        assert verify_password("", hashed) is False

    def test_hash_different_passwords(self):
        """Deux mots de passe différents produisent des hashes différents."""
        h1 = hash_password("P@ssw0rd1!")
        h2 = hash_password("P@ssw0rd2!")
        assert h1 != h2
        assert not verify_password("P@ssw0rd2!", h1)


# ══════════════════════════════════════════════════════════════════════════════
# JWT — create_access_token / create_refresh_token / verify_token
# ══════════════════════════════════════════════════════════════════════════════

class TestJWT:
    """Tests des tokens JWT."""

    def test_create_access_token_returns_string(self):
        """create_access_token retourne une chaîne non vide."""
        token = create_access_token({"sub": str(uuid.uuid4())})
        assert isinstance(token, str)
        assert len(token) > 0

    def test_create_access_token_contains_sub(self):
        """Le payload de l'access token contient le sub."""
        user_id = str(uuid.uuid4())
        token = create_access_token({"sub": user_id})
        payload = verify_token(token, expected_type="access")
        assert payload["sub"] == user_id

    def test_create_access_token_type_is_access(self):
        """L'access token a le type 'access'."""
        token = create_access_token({"sub": str(uuid.uuid4())})
        payload = verify_token(token, expected_type="access")
        assert payload["type"] == "access"

    def test_create_access_token_with_role(self):
        """L'access token peut contenir un rôle."""
        user_id = str(uuid.uuid4())
        token = create_access_token({"sub": user_id, "role": "TRADER"})
        payload = verify_token(token, expected_type="access")
        assert payload["role"] == "TRADER"

    def test_create_access_token_custom_expiry(self):
        """create_access_token accepte une durée d'expiration personnalisée."""
        token = create_access_token(
            {"sub": str(uuid.uuid4())},
            expires_delta=timedelta(hours=2),
        )
        payload = verify_token(token, expected_type="access")
        assert payload is not None

    def test_create_refresh_token_type_is_refresh(self):
        """Le refresh token a le type 'refresh'."""
        token = create_refresh_token({"sub": str(uuid.uuid4())})
        payload = verify_token(token, expected_type="refresh")
        assert payload["type"] == "refresh"

    def test_verify_token_wrong_type_raises(self):
        """verify_token lève JWTError si le type ne correspond pas."""
        access_token = create_access_token({"sub": str(uuid.uuid4())})
        with pytest.raises(JWTError):
            verify_token(access_token, expected_type="refresh")

    def test_verify_token_tampered_raises(self):
        """verify_token lève JWTError pour un token modifié."""
        token = create_access_token({"sub": str(uuid.uuid4())})
        tampered = token[:-5] + "XXXXX"
        with pytest.raises(JWTError):
            verify_token(tampered)

    def test_verify_token_expired_raises(self):
        """verify_token lève JWTError pour un token expiré."""
        token = create_access_token(
            {"sub": str(uuid.uuid4())},
            expires_delta=timedelta(seconds=-1),  # déjà expiré
        )
        with pytest.raises(JWTError):
            verify_token(token)

    def test_verify_token_invalid_string_raises(self):
        """verify_token lève JWTError pour une chaîne aléatoire."""
        with pytest.raises(JWTError):
            verify_token("not.a.valid.token")

    def test_access_and_refresh_tokens_differ(self):
        """Access token et refresh token sont différents."""
        data = {"sub": str(uuid.uuid4())}
        access = create_access_token(data)
        refresh = create_refresh_token(data)
        assert access != refresh


# ══════════════════════════════════════════════════════════════════════════════
# Chiffrement AES-256-GCM
# ══════════════════════════════════════════════════════════════════════════════

class TestEncryption:
    """Tests du chiffrement/déchiffrement AES-256-GCM."""

    def test_encrypt_returns_string(self):
        """encrypt_field retourne une chaîne base64url non vide."""
        result = encrypt_field("ma-clé-api-secrète")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_decrypt_roundtrip(self):
        """encrypt_field puis decrypt_field retourne la valeur originale."""
        original = "super-secret-api-key-12345"
        encrypted = encrypt_field(original)
        decrypted = decrypt_field(encrypted)
        assert decrypted == original

    def test_encrypt_same_value_different_outputs(self):
        """Chiffrer deux fois la même valeur produit des résultats différents (nonce aléatoire)."""
        v = "same-value"
        e1 = encrypt_field(v)
        e2 = encrypt_field(v)
        assert e1 != e2
        # Les deux déchiffrent correctement
        assert decrypt_field(e1) == v
        assert decrypt_field(e2) == v

    def test_encrypt_unicode(self):
        """encrypt_field gère les caractères Unicode (arabe, japonais, émojis)."""
        values = ["مرحبا", "こんにちは", "🚀💰", "Ça c'est français!"]
        for v in values:
            assert decrypt_field(encrypt_field(v)) == v

    def test_encrypt_empty_string(self):
        """encrypt_field/decrypt_field gèrent la chaîne vide."""
        assert decrypt_field(encrypt_field("")) == ""

    def test_decrypt_invalid_data_raises(self):
        """decrypt_field lève ValueError pour des données invalides."""
        with pytest.raises(ValueError):
            decrypt_field("not-valid-base64!!!")

    def test_decrypt_truncated_data_raises(self):
        """decrypt_field lève ValueError si le blob est trop court."""
        short = base64.urlsafe_b64encode(b"tooshort").decode()
        with pytest.raises(ValueError):
            decrypt_field(short)


# ══════════════════════════════════════════════════════════════════════════════
# RBAC — require_role
# ══════════════════════════════════════════════════════════════════════════════

class TestRBAC:
    """Tests de la dépendance RBAC require_role."""

    def _make_user(self, role: Role) -> MagicMock:
        """Crée un mock utilisateur avec le rôle donné."""
        user = MagicMock()
        user.id = uuid.uuid4()
        user.role = role
        user.is_active = True
        return user

    @pytest.mark.asyncio
    async def test_require_role_allowed(self):
        """require_role laisse passer un utilisateur avec le bon rôle."""
        from app.auth.dependencies import require_role
        user = self._make_user(Role.TRADER)
        checker = require_role(Role.TRADER, Role.ADMIN)

        with patch("app.auth.dependencies.get_current_user", return_value=user):
            result = await checker(current_user=user)
            assert result == user

    @pytest.mark.asyncio
    async def test_require_role_denied(self):
        """require_role lève HTTP 403 si le rôle est insuffisant."""
        from app.auth.dependencies import require_role
        user = self._make_user(Role.VIEWER)
        checker = require_role(Role.TRADER, Role.ADMIN)

        with pytest.raises(HTTPException) as exc_info:
            await checker(current_user=user)
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_require_admin_only(self):
        """require_role(ADMIN) refuse TRADER."""
        from app.auth.dependencies import require_role
        user = self._make_user(Role.TRADER)
        checker = require_role(Role.ADMIN)

        with pytest.raises(HTTPException) as exc_info:
            await checker(current_user=user)
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_require_multiple_roles_any_matches(self):
        """require_role accepte si l'un des rôles correspond."""
        from app.auth.dependencies import require_role

        for role in [Role.ADMIN, Role.TRADER, Role.ANALYST]:
            user = self._make_user(role)
            checker = require_role(Role.ADMIN, Role.TRADER, Role.ANALYST)
            result = await checker(current_user=user)
            assert result == user

    @pytest.mark.asyncio
    async def test_require_api_bot_role(self):
        """require_role fonctionne avec API_BOT."""
        from app.auth.dependencies import require_role
        user = self._make_user(Role.API_BOT)
        checker = require_role(Role.API_BOT)
        result = await checker(current_user=user)
        assert result == user


# ══════════════════════════════════════════════════════════════════════════════
# Schémas Pydantic
# ══════════════════════════════════════════════════════════════════════════════

class TestSchemas:
    """Tests des schémas Pydantic."""

    # UserCreate
    def test_user_create_valid(self):
        """UserCreate accepte des données valides."""
        u = UserCreate(email="test@example.com", password="V@lid1Pass!", role=Role.TRADER)
        assert u.email == "test@example.com"
        assert u.role == Role.TRADER

    def test_user_create_default_role(self):
        """UserCreate utilise VIEWER comme rôle par défaut."""
        u = UserCreate(email="test@example.com", password="V@lid1Pass!")
        assert u.role == Role.VIEWER

    def test_user_create_invalid_email(self):
        """UserCreate rejette un e-mail invalide."""
        with pytest.raises(Exception):
            UserCreate(email="not-an-email", password="V@lid1Pass!")

    def test_user_create_password_too_short(self):
        """UserCreate rejette un mot de passe trop court."""
        with pytest.raises(Exception):
            UserCreate(email="test@example.com", password="Short1!")

    def test_user_create_password_no_uppercase(self):
        """UserCreate rejette un mot de passe sans majuscule."""
        with pytest.raises(Exception):
            UserCreate(email="test@example.com", password="nouppercase1!")

    def test_user_create_password_no_special_char(self):
        """UserCreate rejette un mot de passe sans caractère spécial."""
        with pytest.raises(Exception):
            UserCreate(email="test@example.com", password="NoSpecial1234")

    # UserLogin
    def test_user_login_valid(self):
        """UserLogin accepte des données valides."""
        u = UserLogin(email="user@example.com", password="anypassword")
        assert u.email == "user@example.com"

    def test_user_login_invalid_email(self):
        """UserLogin rejette un e-mail invalide."""
        with pytest.raises(Exception):
            UserLogin(email="bad-email", password="password")

    # Token
    def test_token_schema(self):
        """Token contient tous les champs requis."""
        t = Token(
            access_token="abc",
            refresh_token="def",
            token_type="bearer",
            expires_in=1800,
        )
        assert t.token_type == "bearer"
        assert t.expires_in == 1800

    # TokenRefresh
    def test_token_refresh_schema(self):
        """TokenRefresh valide le champ refresh_token."""
        tr = TokenRefresh(refresh_token="some-token")
        assert tr.refresh_token == "some-token"


# ══════════════════════════════════════════════════════════════════════════════
# Role enum
# ══════════════════════════════════════════════════════════════════════════════

class TestRoleEnum:
    """Tests de l'enum Role."""

    def test_all_roles_defined(self):
        """Tous les rôles RBAC sont définis."""
        expected = {"ADMIN", "TRADER", "ANALYST", "VIEWER", "API_BOT"}
        actual = {r.value for r in Role}
        assert actual == expected

    def test_role_is_string(self):
        """Role hérite de str pour la sérialisation JSON."""
        assert isinstance(Role.ADMIN, str)
        assert Role.TRADER == "TRADER"

    def test_role_comparison(self):
        """Les rôles peuvent être comparés."""
        assert Role.ADMIN != Role.VIEWER
        assert Role.ADMIN == Role.ADMIN
