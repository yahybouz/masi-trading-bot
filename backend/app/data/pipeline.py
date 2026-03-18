"""
Pipeline ETL — scrape → transform → validate → store.

Fonctionnalités :
- Extraction depuis le meilleur provider disponible (avec fallback)
- Transformation des données (normalisation, calcul de métriques techniques)
- Validation (vérification de cohérence, détection d'anomalies)
- Stockage en cache Redis (TTL adapté au type de données)
- Scheduler APScheduler : rafraîchissement toutes les 15 min
  pendant les heures de marché MASI (9h30–15h30, UTC+1)
- Logging structuré
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, date, time as dt_time, timedelta, timezone
from typing import Any, Optional

import pandas as pd
import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from app.data.cache import DataCache, CacheKeys, CacheTTL, get_cache
from app.data.providers.data_provider import DataProviderFactory, ProviderName

logger: structlog.BoundLogger = structlog.get_logger(__name__)

# ── Heures de marché MASI ─────────────────────────────────────────────────────
# Bourse de Casablanca : 9h30 – 15h30 heure Maroc (UTC+1, pas de DST)
# On ajoute une petite marge de 5 min avant/après

MOROCCO_UTC_OFFSET = timezone(timedelta(hours=1))  # UTC+1 fixe
MARKET_OPEN  = dt_time(9, 25)    # 9h25 (marge avant ouverture)
MARKET_CLOSE = dt_time(15, 35)   # 15h35 (marge après clôture)
MARKET_DAYS  = {0, 1, 2, 3, 4}  # Lundi–Vendredi (weekday 0–4)

# Tickers à rafraîchir automatiquement
DEFAULT_TICKERS = [
    "ATW", "BCP", "IAM", "CIH", "BOA",
    "CDM", "HPS", "MNG", "TQM", "BMCI",
    "BMCE", "AWB", "GAZ",
]


# ── Helpers utilitaires ───────────────────────────────────────────────────────

def is_market_open(now: Optional[datetime] = None) -> bool:
    """
    Vérifie si la Bourse de Casablanca est actuellement ouverte.

    Args:
        now: Datetime de référence (UTC). Utilise datetime.now(UTC) si None.

    Returns:
        True si les marchés sont ouverts.
    """
    if now is None:
        now = datetime.now(timezone.utc)

    morocco_now = now.astimezone(MOROCCO_UTC_OFFSET)
    weekday = morocco_now.weekday()
    current_time = morocco_now.time()

    return (
        weekday in MARKET_DAYS
        and MARKET_OPEN <= current_time <= MARKET_CLOSE
    )


# ── Étapes ETL ────────────────────────────────────────────────────────────────

class DataTransformer:
    """Transformations et enrichissements des données brutes."""

    @staticmethod
    def normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
        """
        Normalise un DataFrame OHLCV.

        - Force les colonnes en float64
        - Supprime les lignes avec des valeurs manquantes critiques
        - Trie par date croissante
        - Supprime les doublons d'index
        """
        if df.empty:
            return df

        for col in ["Open", "High", "Low", "Close", "Volume"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        df = df.dropna(subset=["Close"])
        df = df[~df.index.duplicated(keep="last")]
        df = df.sort_index()
        return df

    @staticmethod
    def add_returns(df: pd.DataFrame) -> pd.DataFrame:
        """Ajoute les rendements journaliers (returns) et log-returns."""
        import math
        if df.empty or "Close" not in df.columns:
            return df
        df = df.copy()
        df["Return"] = df["Close"].pct_change()

        def _safe_log(x: float) -> Any:
            if pd.isna(x) or x <= 0:
                return pd.NA
            return math.log(x)

        ratio = df["Close"] / df["Close"].shift(1)
        df["LogReturn"] = ratio.apply(_safe_log)
        return df

    @staticmethod
    def add_moving_averages(df: pd.DataFrame, windows: list[int] | None = None) -> pd.DataFrame:
        """Ajoute les moyennes mobiles simples (SMA)."""
        if df.empty or "Close" not in df.columns:
            return df
        df = df.copy()
        for w in (windows or [5, 10, 20, 50, 200]):
            if len(df) >= w:
                df[f"SMA_{w}"] = df["Close"].rolling(window=w).mean()
        return df


class DataValidator:
    """Validation de la cohérence des données boursières."""

    @staticmethod
    def validate_ohlcv(df: pd.DataFrame, ticker: str = "") -> tuple[bool, list[str]]:
        """
        Valide un DataFrame OHLCV.

        Returns:
            (is_valid, list_of_errors)
        """
        errors: list[str] = []

        if df.empty:
            errors.append(f"[{ticker}] DataFrame vide.")
            return False, errors

        required = ["Open", "High", "Low", "Close", "Volume"]
        missing = [c for c in required if c not in df.columns]
        if missing:
            errors.append(f"[{ticker}] Colonnes manquantes : {missing}")

        # High >= Low
        if "High" in df.columns and "Low" in df.columns:
            invalid = df[df["High"] < df["Low"]]
            if not invalid.empty:
                errors.append(f"[{ticker}] {len(invalid)} lignes avec High < Low.")

        # Pas de prix négatifs
        for col in ["Open", "High", "Low", "Close"]:
            if col in df.columns:
                neg = (df[col] < 0).sum()
                if neg > 0:
                    errors.append(f"[{ticker}] {neg} prix négatifs dans '{col}'.")

        # Volume non-négatif
        if "Volume" in df.columns:
            neg_vol = (df["Volume"] < 0).sum()
            if neg_vol > 0:
                errors.append(f"[{ticker}] {neg_vol} volumes négatifs.")

        # Trop de NaN (> 20%)
        null_rate = df[["Open", "High", "Low", "Close"]].isna().mean().max()
        if null_rate > 0.20:
            errors.append(f"[{ticker}] Taux de NaN trop élevé : {null_rate:.1%}.")

        is_valid = len(errors) == 0
        return is_valid, errors

    @staticmethod
    def validate_price(price: float, ticker: str = "") -> bool:
        """Valide qu'un prix est raisonnable (> 0 et < 100 000 MAD)."""
        return 0 < price < 100_000


# ── Pipeline principal ────────────────────────────────────────────────────────

class DataPipeline:
    """
    Pipeline ETL complet : scrape → transform → validate → cache.

    Usage::

        pipeline = DataPipeline()

        # Exécution manuelle
        result = pipeline.run_full()

        # Démarrage du scheduler (non-bloquant)
        pipeline.start_scheduler()
        # ... plus tard ...
        pipeline.stop_scheduler()
    """

    def __init__(
        self,
        factory: Optional[DataProviderFactory] = None,
        cache: Optional[DataCache] = None,
        tickers: Optional[list[str]] = None,
    ) -> None:
        """
        Args:
            factory: Factory de providers (créé si None).
            cache: Cache Redis (utilise singleton si None).
            tickers: Liste de tickers à gérer. Utilise DEFAULT_TICKERS si None.
        """
        self._factory = factory or DataProviderFactory()
        self._cache = cache or get_cache()
        self._tickers = tickers or DEFAULT_TICKERS
        self._transformer = DataTransformer()
        self._validator = DataValidator()
        self._scheduler: Optional[BackgroundScheduler] = None
        self._log = logger.bind(component="DataPipeline")

    # ── Étapes individuelles ──────────────────────────────────────────────────

    def _step_extract_masi(self) -> Optional[dict[str, Any]]:
        """Extrait l'indice MASI."""
        try:
            provider = self._factory.get_provider_with_fallback("masi_index")
            masi = provider.get_masi_index()
            return {
                "value": masi.value,
                "variation": masi.variation,
                "volume": masi.volume,
                "timestamp": masi.timestamp.isoformat(),
                "provider": provider.name.value,
            }
        except Exception as exc:
            self._log.error("extract_masi_failed", error=str(exc))
            return None

    def _step_extract_price(self, ticker: str) -> Optional[dict[str, Any]]:
        """Extrait le prix courant d'un titre."""
        try:
            provider = self._factory.get_provider_with_fallback("stock_price", preferred=ProviderName.BOURSA)
            price = provider.get_stock_price(ticker)
            return {
                "ticker": price.ticker,
                "price": price.price,
                "variation": price.variation,
                "volume": price.volume,
                "timestamp": price.timestamp.isoformat(),
                "provider": provider.name.value,
            }
        except Exception as exc:
            # Fallback Yahoo
            try:
                yahoo = self._factory.get_provider(preferred=ProviderName.YAHOO)
                price = yahoo.get_stock_price(ticker)
                return {
                    "ticker": price.ticker,
                    "price": price.price,
                    "variation": price.variation,
                    "volume": price.volume,
                    "timestamp": price.timestamp.isoformat(),
                    "provider": "yahoo (fallback)",
                }
            except Exception as exc2:
                self._log.error("extract_price_failed", ticker=ticker, error=str(exc2))
                return None

    def _step_extract_historical(
        self, ticker: str, period: str = "1y"
    ) -> Optional[pd.DataFrame]:
        """Extrait l'historique d'un titre via Yahoo (données complètes)."""
        try:
            provider = self._factory.get_provider(preferred=ProviderName.YAHOO)
            df = provider.get_historical(ticker, period=period)
            return df if not df.empty else None
        except Exception as exc:
            self._log.error("extract_historical_failed", ticker=ticker, error=str(exc))
            return None

    def _step_transform(self, df: pd.DataFrame, ticker: str) -> pd.DataFrame:
        """Transforme les données OHLCV."""
        df = self._transformer.normalize_ohlcv(df)
        df = self._transformer.add_moving_averages(df)
        return df

    def _step_validate(self, df: pd.DataFrame, ticker: str) -> bool:
        """Valide les données et logue les erreurs."""
        is_valid, errors = self._validator.validate_ohlcv(df, ticker)
        if not is_valid:
            for err in errors:
                self._log.warning("validation_error", message=err)
        return is_valid

    def _step_store(self, key: str, value: Any, ttl: int) -> None:
        """Stocke en cache Redis."""
        success = self._cache.set(key, value, ttl=ttl)
        if not success:
            self._log.warning("cache_store_failed", key=key)

    # ── Jobs de rafraîchissement ──────────────────────────────────────────────

    def refresh_masi_index(self) -> None:
        """Job : rafraîchit l'indice MASI."""
        self._log.info("job_start", job="refresh_masi_index")
        data = self._step_extract_masi()
        if data:
            self._step_store(CacheKeys.masi_index(), data, CacheTTL.MASI_INDEX)
            self._log.info("job_done", job="refresh_masi_index", value=data.get("value"))

    def refresh_prices(self) -> None:
        """Job : rafraîchit les prix de tous les tickers configurés."""
        self._log.info("job_start", job="refresh_prices", tickers=len(self._tickers))
        success = 0
        for ticker in self._tickers:
            data = self._step_extract_price(ticker)
            if data:
                self._step_store(
                    CacheKeys.stock_price(ticker),
                    data,
                    CacheTTL.STOCK_PRICE,
                )
                success += 1
        self._log.info("job_done", job="refresh_prices", success=success, total=len(self._tickers))

    def refresh_historical(self, period: str = "6mo") -> None:
        """Job : rafraîchit les historiques de tous les tickers."""
        self._log.info("job_start", job="refresh_historical")
        for ticker in self._tickers:
            df_raw = self._step_extract_historical(ticker, period=period)
            if df_raw is None:
                continue
            df = self._step_transform(df_raw, ticker)
            if not self._step_validate(df, ticker):
                continue
            self._step_store(
                CacheKeys.historical(ticker, period),
                df,
                CacheTTL.HISTORICAL,
            )
        self._log.info("job_done", job="refresh_historical")

    def run_full(self) -> dict[str, Any]:
        """
        Exécute le pipeline complet manuellement (utile au démarrage).

        Returns:
            Rapport d'exécution avec compteurs de succès/échecs.
        """
        self._log.info("pipeline_full_run_start")
        start = datetime.utcnow()

        self.refresh_masi_index()
        self.refresh_prices()
        # Historiques en dehors du marché pour ne pas surcharger
        if not is_market_open():
            self.refresh_historical()

        duration = (datetime.utcnow() - start).total_seconds()
        report = {
            "status": "done",
            "duration_seconds": round(duration, 2),
            "timestamp": start.isoformat(),
            "market_open": is_market_open(),
            "tickers": self._tickers,
        }
        self._log.info("pipeline_full_run_done", **report)
        return report

    # ── Scheduler ─────────────────────────────────────────────────────────────

    def start_scheduler(self) -> None:
        """
        Démarre le scheduler APScheduler (BackgroundScheduler).

        Jobs planifiés :
        - refresh_masi_index : toutes les 15 min pendant les heures de marché
        - refresh_prices      : toutes les 15 min pendant les heures de marché
        - refresh_historical  : une fois par jour à 16h00 (après clôture)
        """
        if self._scheduler and self._scheduler.running:
            self._log.warning("scheduler_already_running")
            return

        self._scheduler = BackgroundScheduler(timezone="Africa/Casablanca")

        # ── Rafraîchissement intraday (9h30–15h30, toutes les 15 min) ────────
        self._scheduler.add_job(
            func=self._run_if_market_open,
            args=[self.refresh_masi_index],
            trigger=IntervalTrigger(minutes=15),
            id="refresh_masi_intraday",
            name="Refresh MASI Index (intraday)",
            replace_existing=True,
            max_instances=1,
        )

        self._scheduler.add_job(
            func=self._run_if_market_open,
            args=[self.refresh_prices],
            trigger=IntervalTrigger(minutes=15),
            id="refresh_prices_intraday",
            name="Refresh Stock Prices (intraday)",
            replace_existing=True,
            max_instances=1,
        )

        # ── Rafraîchissement EOD (après clôture) ──────────────────────────────
        self._scheduler.add_job(
            func=self.refresh_historical,
            trigger=CronTrigger(
                hour=16,
                minute=0,
                day_of_week="mon-fri",
                timezone="Africa/Casablanca",
            ),
            id="refresh_historical_eod",
            name="Refresh Historical Data (EOD)",
            replace_existing=True,
            max_instances=1,
        )

        self._scheduler.start()
        self._log.info("scheduler_started", jobs=len(self._scheduler.get_jobs()))

    def _run_if_market_open(self, job_fn: Any) -> None:
        """Wrapper qui n'exécute un job que si le marché est ouvert."""
        if is_market_open():
            job_fn()
        else:
            self._log.debug("job_skipped_market_closed", job=getattr(job_fn, "__name__", str(job_fn)))

    def stop_scheduler(self) -> None:
        """Arrête le scheduler proprement."""
        if self._scheduler and self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            self._log.info("scheduler_stopped")

    def get_scheduler_status(self) -> dict[str, Any]:
        """Retourne l'état du scheduler et la liste des jobs planifiés."""
        if not self._scheduler:
            return {"running": False, "jobs": []}
        return {
            "running": self._scheduler.running,
            "jobs": [
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run": str(job.next_run_time) if job.next_run_time else None,
                }
                for job in self._scheduler.get_jobs()
            ],
        }


# ── Singleton global ──────────────────────────────────────────────────────────

_pipeline_instance: Optional[DataPipeline] = None


def get_pipeline() -> DataPipeline:
    """Retourne l'instance singleton du pipeline (lazy init)."""
    global _pipeline_instance
    if _pipeline_instance is None:
        _pipeline_instance = DataPipeline()
    return _pipeline_instance
