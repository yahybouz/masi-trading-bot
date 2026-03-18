"""
DataProvider — interface abstraite et factory pour les sources de données boursières.

Architecture :
- DataProvider : ABC définissant le contrat de chaque provider.
- BoursaProvider : wrapper autour de BoursaScraper.
- YahooProvider  : wrapper autour de YahooScraper.
- DataProviderFactory : sélectionne le meilleur provider disponible
  et gère le fallback automatique.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from datetime import date
from enum import Enum, auto
from typing import Any, Optional

import pandas as pd
import structlog

from app.data.scrapers.boursa_scraper import BoursaScraper, MasiIndex, StockInfo, StockPrice, DailyBar
from app.data.scrapers.yahoo_scraper import YahooScraper

logger: structlog.BoundLogger = structlog.get_logger(__name__)

# ── Enum des providers disponibles ───────────────────────────────────────────

class ProviderName(str, Enum):
    BOURSA = "boursa"
    YAHOO  = "yahoo"


# ── Interface abstraite ───────────────────────────────────────────────────────

class DataProvider(ABC):
    """
    Interface abstraite pour un provider de données boursières.

    Tous les providers doivent implémenter ces méthodes.
    La propriété `is_available` permet au factory de sonder l'état du provider.
    """

    name: ProviderName

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """True si le provider est opérationnel (connectivité, credentials…)."""
        ...

    @abstractmethod
    def get_masi_index(self) -> MasiIndex:
        """Retourne la valeur courante de l'indice MASI."""
        ...

    @abstractmethod
    def get_stock_list(self) -> list[StockInfo]:
        """Retourne la liste des titres cotés."""
        ...

    @abstractmethod
    def get_stock_price(self, ticker: str) -> StockPrice:
        """Retourne le prix courant d'un titre."""
        ...

    @abstractmethod
    def get_historical(
        self,
        ticker: str,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        period: str = "1y",
    ) -> pd.DataFrame:
        """Retourne les données historiques OHLCV."""
        ...


# ── Implémentation BoursaProvider ─────────────────────────────────────────────

class BoursaProvider(DataProvider):
    """
    Provider wrappant BoursaScraper (Bourse de Casablanca).
    Priorité haute pour les données locales officielles.
    """

    name = ProviderName.BOURSA

    def __init__(self) -> None:
        self._scraper = BoursaScraper()
        self._log = logger.bind(provider=self.name)
        self._available: Optional[bool] = None
        self._last_probe: float = 0.0
        self._probe_ttl: float = 120.0  # Re-sonde toutes les 2 min

    @property
    def is_available(self) -> bool:
        now = time.monotonic()
        if self._available is not None and (now - self._last_probe) < self._probe_ttl:
            return self._available
        try:
            self._scraper.get_masi_index()
            self._available = True
            self._log.info("probe_success")
        except Exception as exc:
            self._available = False
            self._log.warning("probe_failed", error=str(exc))
        finally:
            self._last_probe = now
        return self._available

    def get_masi_index(self) -> MasiIndex:
        return self._scraper.get_masi_index()

    def get_stock_list(self) -> list[StockInfo]:
        return self._scraper.get_stock_list()

    def get_stock_price(self, ticker: str) -> StockPrice:
        return self._scraper.get_stock_price(ticker)

    def get_historical(
        self,
        ticker: str,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        period: str = "1y",
    ) -> pd.DataFrame:
        if date_from is None or date_to is None:
            raise ValueError("BoursaProvider requiert date_from et date_to explicites.")
        bars = self._scraper.get_daily_data(ticker, date_from, date_to)
        if not bars:
            return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])

        df = pd.DataFrame([
            {
                "Date": b.date,
                "Open": b.open,
                "High": b.high,
                "Low": b.low,
                "Close": b.close,
                "Volume": b.volume,
            }
            for b in bars
        ])
        df["Date"] = pd.to_datetime(df["Date"])
        df = df.set_index("Date")
        return df


# ── Implémentation YahooProvider ──────────────────────────────────────────────

class YahooProvider(DataProvider):
    """
    Provider wrappant YahooScraper (yfinance).
    Utilisé en priorité secondaire ou en fallback.
    """

    name = ProviderName.YAHOO

    def __init__(self) -> None:
        self._scraper = YahooScraper()
        self._log = logger.bind(provider=self.name)
        self._available: Optional[bool] = None
        self._last_probe: float = 0.0
        self._probe_ttl: float = 120.0

    @property
    def is_available(self) -> bool:
        now = time.monotonic()
        if self._available is not None and (now - self._last_probe) < self._probe_ttl:
            return self._available
        try:
            df = self._scraper.get_historical("ATW.CS", period="5d")
            self._available = not df.empty
            self._log.info("probe_success", rows=len(df))
        except Exception as exc:
            self._available = False
            self._log.warning("probe_failed", error=str(exc))
        finally:
            self._last_probe = now
        return self._available

    def get_masi_index(self) -> MasiIndex:
        """Approximation via Yahoo (^MASI ou ^MADEX)."""
        import yfinance as yf  # local import pour tests
        for symbol in ("^MASI", "^MADEX"):
            try:
                info = yf.Ticker(symbol).info
                price = info.get("regularMarketPrice") or info.get("previousClose")
                if price:
                    prev = info.get("regularMarketPreviousClose") or price
                    variation = (price - prev) / prev * 100 if prev else 0.0
                    return MasiIndex(value=price, variation=variation, volume=None)
            except Exception:
                continue
        raise ValueError("MASI index non disponible via Yahoo Finance.")

    def get_stock_list(self) -> list[StockInfo]:
        """Retourne la liste statique connue des titres marocains."""
        from app.data.scrapers.yahoo_scraper import MOROCCAN_TICKERS
        return [
            StockInfo(ticker=mnemo, name=yahoo_ticker)
            for mnemo, yahoo_ticker in MOROCCAN_TICKERS.items()
        ]

    def get_stock_price(self, ticker: str) -> StockPrice:
        data = self._scraper.get_realtime(ticker)
        return StockPrice(
            ticker=ticker,
            price=data.get("price") or 0.0,
            variation=data.get("change_pct") or 0.0,
            volume=data.get("volume"),
        )

    def get_historical(
        self,
        ticker: str,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        period: str = "1y",
    ) -> pd.DataFrame:
        return self._scraper.get_historical(ticker, period=period)


# ── DataProviderFactory ───────────────────────────────────────────────────────

class DataProviderFactory:
    """
    Factory qui sélectionne le meilleur provider disponible et gère le fallback.

    Ordre de priorité par défaut :
    1. BoursaProvider (source officielle)
    2. YahooProvider  (fallback)

    Usage::

        factory = DataProviderFactory()
        provider = factory.get_provider()
        masi = provider.get_masi_index()

        # Forcer un provider spécifique
        yahoo = factory.get_provider(preferred=ProviderName.YAHOO)
    """

    def __init__(
        self,
        priority: Optional[list[ProviderName]] = None,
    ) -> None:
        """
        Args:
            priority: Ordre de priorité des providers.
                      Par défaut : [BOURSA, YAHOO].
        """
        self._priority = priority or [ProviderName.BOURSA, ProviderName.YAHOO]
        self._providers: dict[ProviderName, DataProvider] = {
            ProviderName.BOURSA: BoursaProvider(),
            ProviderName.YAHOO:  YahooProvider(),
        }
        self._log = logger.bind(component="DataProviderFactory")

    def get_provider(
        self,
        preferred: Optional[ProviderName] = None,
    ) -> DataProvider:
        """
        Retourne le meilleur provider disponible.

        Args:
            preferred: Si fourni, tente ce provider en premier.

        Returns:
            Un DataProvider opérationnel.

        Raises:
            RuntimeError: Si aucun provider n'est disponible.
        """
        order = list(self._priority)
        if preferred and preferred in self._providers:
            order = [preferred] + [p for p in order if p != preferred]

        for name in order:
            provider = self._providers[name]
            if provider.is_available:
                self._log.info("provider_selected", name=name)
                return provider
            self._log.warning("provider_unavailable", name=name)

        raise RuntimeError(
            "Aucun provider de données disponible. "
            "Vérifiez la connectivité réseau et les credentials."
        )

    def get_provider_with_fallback(
        self,
        operation: str,
        preferred: Optional[ProviderName] = None,
    ) -> DataProvider:
        """
        Retourne le provider en loguant explicitement le fallback.

        Args:
            operation: Nom de l'opération (pour les logs).
            preferred: Provider préféré.

        Returns:
            Un DataProvider opérationnel.
        """
        try:
            provider = self.get_provider(preferred=preferred)
            self._log.info("provider_ready", operation=operation, provider=provider.name)
            return provider
        except RuntimeError as exc:
            self._log.error("all_providers_down", operation=operation, error=str(exc))
            raise

    def probe_all(self) -> dict[ProviderName, bool]:
        """
        Sonde tous les providers et retourne leur état de disponibilité.

        Returns:
            Dictionnaire {ProviderName: bool}.
        """
        statuses = {
            name: provider.is_available
            for name, provider in self._providers.items()
        }
        self._log.info("probe_all_done", statuses={k.value: v for k, v in statuses.items()})
        return statuses
