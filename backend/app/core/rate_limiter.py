"""
Rate Limiting Redis — MASI Trading Bot.

Implémente un limiteur de débit par fenêtre glissante (sliding window)
basé sur Redis, avec trois niveaux de contrôle :

  1. Par adresse IP     : 100 requêtes / minute
  2. Par utilisateur   : 1 000 requêtes / minute
  3. Par endpoint sensible (ex. /auth/login) : 5 requêtes / minute

Usage (middleware FastAPI) :

    from app.core.rate_limiter import RateLimiter, RateLimitExceeded

    limiter = RateLimiter()

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        await limiter.check(request)
        return await call_next(request)
"""

import time
from enum import Enum
from typing import Optional

import redis
import structlog
from fastapi import HTTPException, Request, status

from app.core.config import settings

logger = structlog.get_logger(__name__)


# ── Configuration des limites ─────────────────────────────────────────────────

class RateLimitConfig:
    """Centralise la configuration des limites de débit."""

    # Limite par IP
    IP_MAX_REQUESTS: int = 100
    IP_WINDOW_SECONDS: int = 60

    # Limite par utilisateur authentifié
    USER_MAX_REQUESTS: int = 1000
    USER_WINDOW_SECONDS: int = 60

    # Limite sur les endpoints sensibles
    SENSITIVE_MAX_REQUESTS: int = 5
    SENSITIVE_WINDOW_SECONDS: int = 60

    # Endpoints considérés comme sensibles
    SENSITIVE_ENDPOINTS: frozenset[str] = frozenset({
        "/auth/login",
        "/auth/register",
        "/auth/refresh",
    })


# ── Exceptions ────────────────────────────────────────────────────────────────

class RateLimitExceeded(HTTPException):
    """Levée quand un client dépasse la limite de débit autorisée."""

    def __init__(self, limit_type: str, retry_after: int = 60) -> None:
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Trop de requêtes ({limit_type}). "
                f"Réessayez dans {retry_after} secondes."
            ),
            headers={"Retry-After": str(retry_after)},
        )


# ── Implémentation ────────────────────────────────────────────────────────────

class RateLimiter:
    """Limiteur de débit basé sur Redis (sliding window counter).

    Args:
        redis_url:  URL Redis (par défaut depuis les settings).
        config:     Configuration des limites (par défaut :class:`RateLimitConfig`).
    """

    def __init__(
        self,
        redis_url: Optional[str] = None,
        config: Optional[RateLimitConfig] = None,
    ) -> None:
        _url = redis_url or settings.REDIS_URL
        self._redis: redis.Redis = redis.from_url(
            _url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        self._cfg = config or RateLimitConfig()

    # ── API publique ──────────────────────────────────────────────────────────

    async def check(self, request: Request) -> None:
        """Vérifie toutes les limites applicables pour une requête entrante.

        Applique dans l'ordre :
          1. Limite par endpoint sensible
          2. Limite par IP
          3. Limite par utilisateur (si token JWT présent)

        Args:
            request: Requête FastAPI entrante.

        Raises:
            :class:`RateLimitExceeded`: Si une limite est dépassée.
        """
        path = request.url.path
        ip = self._extract_ip(request)
        user_id = self._extract_user_id(request)

        # 1. Endpoint sensible (priorité haute)
        if path in self._cfg.SENSITIVE_ENDPOINTS:
            key = f"rl:sensitive:{path}:{ip}"
            self._enforce(
                key=key,
                max_requests=self._cfg.SENSITIVE_MAX_REQUESTS,
                window=self._cfg.SENSITIVE_WINDOW_SECONDS,
                limit_type=f"endpoint {path}",
            )

        # 2. Par IP
        ip_key = f"rl:ip:{ip}"
        self._enforce(
            key=ip_key,
            max_requests=self._cfg.IP_MAX_REQUESTS,
            window=self._cfg.IP_WINDOW_SECONDS,
            limit_type="IP",
        )

        # 3. Par utilisateur authentifié
        if user_id:
            user_key = f"rl:user:{user_id}"
            self._enforce(
                key=user_key,
                max_requests=self._cfg.USER_MAX_REQUESTS,
                window=self._cfg.USER_WINDOW_SECONDS,
                limit_type="utilisateur",
            )

    def get_limit_status(self, key: str, window: int) -> dict[str, int]:
        """Retourne le compteur actuel pour une clé Redis donnée.

        Utile pour exposer des en-têtes X-RateLimit-* dans les réponses.

        Args:
            key:    Clé Redis du compteur.
            window: Fenêtre en secondes.

        Returns:
            Dictionnaire ``{"count": int, "ttl": int}``.
        """
        try:
            count = int(self._redis.get(key) or 0)
            ttl = self._redis.ttl(key)
            return {"count": count, "ttl": max(ttl, 0)}
        except redis.RedisError as exc:
            logger.warning("rate_limiter.status_error", key=key, error=str(exc))
            return {"count": 0, "ttl": window}

    # ── Méthodes privées ──────────────────────────────────────────────────────

    def _enforce(
        self,
        key: str,
        max_requests: int,
        window: int,
        limit_type: str,
    ) -> None:
        """Incrémente le compteur Redis et lève :class:`RateLimitExceeded` si dépassé.

        Utilise INCR + EXPIRE via pipeline pour garantir l'atomicité.

        Args:
            key:          Clé Redis unique pour ce compteur.
            max_requests: Nombre maximum de requêtes autorisées.
            window:       Durée de la fenêtre en secondes.
            limit_type:   Libellé pour le message d'erreur.

        Raises:
            :class:`RateLimitExceeded`: Si le compteur dépasse la limite.
        """
        try:
            pipe = self._redis.pipeline()
            pipe.incr(key)
            pipe.expire(key, window)
            results = pipe.execute()
            count: int = results[0]
        except redis.RedisError as exc:
            # En cas d'indisponibilité Redis, on laisse passer (fail open)
            # pour ne pas bloquer le service. Logguer l'anomalie.
            logger.error(
                "rate_limiter.redis_error",
                key=key,
                error=str(exc),
            )
            return

        if count > max_requests:
            ttl = self._redis.ttl(key)
            retry_after = max(int(ttl), 1)
            logger.warning(
                "rate_limiter.exceeded",
                key=key,
                count=count,
                limit=max_requests,
                limit_type=limit_type,
            )
            raise RateLimitExceeded(limit_type=limit_type, retry_after=retry_after)

    @staticmethod
    def _extract_ip(request: Request) -> str:
        """Extrait l'IP réelle du client en tenant compte des proxys."""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        if request.client:
            return request.client.host
        return "unknown"

    @staticmethod
    def _extract_user_id(request: Request) -> Optional[str]:
        """Tente d'extraire l'identifiant utilisateur du Bearer token (sans DB).

        Utilise un décodage sans vérification de signature pour éviter
        un appel DB dans le middleware.  La validation complète est faite
        par les dépendances des endpoints.
        """
        auth_header: Optional[str] = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return None
        token = auth_header[7:]
        try:
            from jose import jwt as _jwt
            payload = _jwt.decode(
                token,
                options={"verify_signature": False, "verify_exp": False},
                algorithms=[settings.JWT_ALGORITHM],
            )
            return payload.get("sub")
        except Exception:  # noqa: BLE001
            return None


# ── Instance globale ──────────────────────────────────────────────────────────

# Peut être importé directement et utilisé comme middleware.
rate_limiter = RateLimiter()


# ── Middleware FastAPI helper ─────────────────────────────────────────────────

async def rate_limit_middleware(request: Request, call_next):
    """Middleware ASGI à brancher dans l'application FastAPI.

    Example::

        from app.core.rate_limiter import rate_limit_middleware
        app.middleware("http")(rate_limit_middleware)
    """
    await rate_limiter.check(request)
    response = await call_next(request)

    # Ajouter les en-têtes informatifs sur la limite IP
    ip = RateLimiter._extract_ip(request)
    status_info = rate_limiter.get_limit_status(
        f"rl:ip:{ip}", RateLimitConfig.IP_WINDOW_SECONDS
    )
    remaining = max(RateLimitConfig.IP_MAX_REQUESTS - status_info["count"], 0)
    response.headers["X-RateLimit-Limit"] = str(RateLimitConfig.IP_MAX_REQUESTS)
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    response.headers["X-RateLimit-Reset"] = str(int(time.time()) + status_info["ttl"])

    return response
