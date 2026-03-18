"""
Cache Redis pour les données boursières.

Fonctionnalités :
- TTL configurable par type de données
- Sérialisation JSON transparente (avec support pandas DataFrame)
- Invalidation manuelle et par pattern
- Logging structuré
- Gestion dégradée si Redis est indisponible (no-op silencieux)
"""

from __future__ import annotations

import json
import pickle
from datetime import timedelta
from enum import Enum
from typing import Any, Optional, Union

import pandas as pd
import redis
import structlog

from app.core.config import settings

logger: structlog.BoundLogger = structlog.get_logger(__name__)

# ── TTL par défaut par type de données (secondes) ────────────────────────────

class CacheTTL(int, Enum):
    """TTL prédéfinis pour les différents types de données."""
    MASI_INDEX   = 60        # 1 minute  — données quasi-temps réel
    STOCK_PRICE  = 60        # 1 minute
    STOCK_LIST   = 3_600     # 1 heure   — liste des titres (stable)
    HISTORICAL   = 86_400    # 24 heures — données historiques
    MARKET_DATA  = 300       # 5 minutes — indices / devises
    DEFAULT      = 900       # 15 minutes — fallback générique


# ── Préfixes de clés ──────────────────────────────────────────────────────────

KEY_PREFIX = "masi:"

class CacheKeys:
    """Générateurs de clés Redis normalisées."""

    @staticmethod
    def masi_index() -> str:
        return f"{KEY_PREFIX}index:masi"

    @staticmethod
    def stock_list() -> str:
        return f"{KEY_PREFIX}stocks:list"

    @staticmethod
    def stock_price(ticker: str) -> str:
        return f"{KEY_PREFIX}price:{ticker.upper()}"

    @staticmethod
    def historical(ticker: str, period: str) -> str:
        return f"{KEY_PREFIX}hist:{ticker.upper()}:{period}"

    @staticmethod
    def market_data() -> str:
        return f"{KEY_PREFIX}market:global"

    @staticmethod
    def custom(key: str) -> str:
        return f"{KEY_PREFIX}{key}"


# ── Sérialiseur ───────────────────────────────────────────────────────────────

class _Serializer:
    """
    Sérialise/désérialise les valeurs pour Redis.
    - dict/list/scalaires → JSON
    - pd.DataFrame → pickle (préservation des types float64, DatetimeIndex…)
    """

    DF_MARKER = "__df__"

    @classmethod
    def dumps(cls, value: Any) -> bytes:
        if isinstance(value, pd.DataFrame):
            payload = {cls.DF_MARKER: True, "data": pickle.dumps(value).hex()}
            return json.dumps(payload).encode()
        return json.dumps(value, default=str).encode()

    @classmethod
    def loads(cls, data: bytes) -> Any:
        obj = json.loads(data.decode())
        if isinstance(obj, dict) and obj.get(cls.DF_MARKER):
            return pickle.loads(bytes.fromhex(obj["data"]))
        return obj


# ── Client Cache ──────────────────────────────────────────────────────────────

class DataCache:
    """
    Cache Redis pour les données boursières du MASI Trading Bot.

    Usage::

        cache = DataCache()

        # Écriture
        cache.set(CacheKeys.masi_index(), masi_data, ttl=CacheTTL.MASI_INDEX)

        # Lecture
        data = cache.get(CacheKeys.masi_index())
        if data is None:
            data = fetch_from_source()
            cache.set(CacheKeys.masi_index(), data, ttl=CacheTTL.MASI_INDEX)

        # Helper get_or_set
        data = cache.get_or_set(
            key=CacheKeys.stock_price("ATW"),
            loader=lambda: scraper.get_stock_price("ATW"),
            ttl=CacheTTL.STOCK_PRICE,
        )
    """

    def __init__(
        self,
        redis_url: Optional[str] = None,
        default_ttl: int = CacheTTL.DEFAULT,
    ) -> None:
        """
        Args:
            redis_url: URL Redis (redis://host:port/db). Utilise settings si None.
            default_ttl: TTL par défaut en secondes.
        """
        self._url = redis_url or settings.REDIS_URL
        self._default_ttl = default_ttl
        self._log = logger.bind(component="DataCache")
        self._client: Optional[redis.Redis] = None
        self._available = False
        self._connect()

    def _connect(self) -> None:
        """Initialise la connexion Redis (silencieux si échec)."""
        try:
            self._client = redis.from_url(
                self._url,
                decode_responses=False,
                socket_connect_timeout=3,
                socket_timeout=3,
            )
            self._client.ping()
            self._available = True
            self._log.info("redis_connected", url=self._url)
        except Exception as exc:
            self._available = False
            self._log.warning(
                "redis_unavailable",
                url=self._url,
                error=str(exc),
            )

    @property
    def is_available(self) -> bool:
        """True si Redis est connecté et opérationnel."""
        return self._available

    def get(self, key: str) -> Optional[Any]:
        """
        Récupère une valeur depuis le cache.

        Args:
            key: Clé Redis.

        Returns:
            Valeur désérialisée, ou None si absente / Redis indisponible.
        """
        if not self._available or self._client is None:
            return None
        try:
            raw = self._client.get(key)
            if raw is None:
                self._log.debug("cache_miss", key=key)
                return None
            value = _Serializer.loads(raw)
            self._log.debug("cache_hit", key=key)
            return value
        except Exception as exc:
            self._log.warning("cache_get_error", key=key, error=str(exc))
            return None

    def set(
        self,
        key: str,
        value: Any,
        ttl: Union[int, CacheTTL, timedelta, None] = None,
    ) -> bool:
        """
        Stocke une valeur dans le cache.

        Args:
            key: Clé Redis.
            value: Valeur à stocker (dict, list, scalar, DataFrame).
            ttl: Durée de vie en secondes (ou timedelta). Utilise default_ttl si None.

        Returns:
            True si l'écriture a réussi.
        """
        if not self._available or self._client is None:
            return False
        if ttl is None:
            ttl = self._default_ttl
        if isinstance(ttl, timedelta):
            ttl = int(ttl.total_seconds())
        else:
            ttl = int(ttl)

        try:
            raw = _Serializer.dumps(value)
            self._client.setex(key, ttl, raw)
            self._log.debug("cache_set", key=key, ttl=ttl)
            return True
        except Exception as exc:
            self._log.warning("cache_set_error", key=key, error=str(exc))
            return False

    def delete(self, key: str) -> bool:
        """Supprime une clé du cache."""
        if not self._available or self._client is None:
            return False
        try:
            self._client.delete(key)
            self._log.debug("cache_delete", key=key)
            return True
        except Exception as exc:
            self._log.warning("cache_delete_error", key=key, error=str(exc))
            return False

    def delete_pattern(self, pattern: str) -> int:
        """
        Supprime toutes les clés correspondant à un pattern glob.

        Args:
            pattern: Ex. "masi:price:*".

        Returns:
            Nombre de clés supprimées.
        """
        if not self._available or self._client is None:
            return 0
        try:
            keys = list(self._client.scan_iter(pattern))
            if keys:
                deleted = self._client.delete(*keys)
                self._log.info("cache_delete_pattern", pattern=pattern, deleted=deleted)
                return deleted
            return 0
        except Exception as exc:
            self._log.warning("cache_delete_pattern_error", pattern=pattern, error=str(exc))
            return 0

    def get_or_set(
        self,
        key: str,
        loader: Any,   # Callable[[], Any]
        ttl: Union[int, CacheTTL, None] = None,
    ) -> Any:
        """
        Récupère depuis le cache ou charge via `loader` et met en cache.

        Args:
            key: Clé Redis.
            loader: Callable sans argument retournant la valeur fraîche.
            ttl: TTL en secondes.

        Returns:
            Valeur (depuis cache ou fraîchement chargée).
        """
        cached = self.get(key)
        if cached is not None:
            return cached

        value = loader()
        self.set(key, value, ttl=ttl)
        return value

    def ttl(self, key: str) -> Optional[int]:
        """Retourne le TTL restant d'une clé (secondes), ou None si absente."""
        if not self._available or self._client is None:
            return None
        try:
            result = self._client.ttl(key)
            return result if result >= 0 else None
        except Exception:
            return None

    def flush_all_masi(self) -> int:
        """Invalide tout le cache MASI (préfixe 'masi:')."""
        return self.delete_pattern(f"{KEY_PREFIX}*")

    def ping(self) -> bool:
        """Vérifie que Redis est joignable."""
        if self._client is None:
            return False
        try:
            return self._client.ping()
        except Exception:
            return False


# ── Singleton global (optionnel) ──────────────────────────────────────────────

_cache_instance: Optional[DataCache] = None


def get_cache() -> DataCache:
    """Retourne l'instance singleton du cache (lazy init)."""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = DataCache()
    return _cache_instance
