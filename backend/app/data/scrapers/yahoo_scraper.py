"""
YahooScraper — données boursières marocaines via yfinance.

Les tickers marocains sur Yahoo Finance sont suffixés `.CS`
(Casablanca Stock Exchange), ex. : ATW.CS, BCP.CS, IAM.CS.

Fonctionnalités :
- Données historiques (OHLCV)
- Prix en quasi-temps réel (info())
- Données de marché globales (indices, devises)
- Logging structuré (structlog)
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Optional

import pandas as pd
import structlog
import yfinance as yf

logger: structlog.BoundLogger = structlog.get_logger(__name__)

# ── Constantes ────────────────────────────────────────────────────────────────

# Indices / devises pertinents pour le marché marocain
MARKET_SYMBOLS = {
    "MASI":   "^MASI",      # MASI (si disponible sur Yahoo)
    "MADEX":  "^MADEX",
    "USD_MAD": "USDMAD=X",
    "EUR_MAD": "EURMAD=X",
    "OIL_WTI": "CL=F",
    "GOLD":    "GC=F",
}

# Tickers marocains connus (mnémonique → ticker Yahoo)
MOROCCAN_TICKERS: dict[str, str] = {
    "ATW":  "ATW.CS",
    "BCP":  "BCP.CS",
    "IAM":  "IAM.CS",
    "CIH":  "CIH.CS",
    "BOA":  "BOA.CS",
    "CDM":  "CDM.CS",
    "HPS":  "HPS.CS",
    "MNG":  "MNG.CS",
    "TQM":  "TQM.CS",
    "BMCI": "BMCI.CS",
    "BMCE": "BMCE.CS",
    "AWB":  "AWB.CS",
    "GAZ":  "GAZ.CS",
    "LYDEC":"LYDEC.CS",
    "ONA":  "ONA.CS",
    "WAA":  "WAA.CS",
}

VALID_PERIODS = {"1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"}
VALID_INTERVALS = {"1m", "2m", "5m", "15m", "30m", "60m", "90m", "1h", "1d", "5d", "1wk", "1mo", "3mo"}


class YahooScraper:
    """
    Scraper basé sur yfinance pour les données boursières marocaines.

    Usage::

        scraper = YahooScraper()
        hist = scraper.get_historical("ATW.CS", period="6mo")
        rt   = scraper.get_realtime("ATW.CS")
        mkt  = scraper.get_market_data()
    """

    def __init__(self, cache_ttl_seconds: int = 60) -> None:
        """
        Args:
            cache_ttl_seconds: Durée de mise en cache des appels info() (secondes).
        """
        self._cache_ttl = cache_ttl_seconds
        self._info_cache: dict[str, tuple[dict[str, Any], float]] = {}
        self._log = logger.bind(scraper="YahooScraper")

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def normalize_ticker(ticker: str) -> str:
        """
        Normalise un ticker marocain vers le format Yahoo Finance (.CS).

        Ex: "ATW" → "ATW.CS", "ATW.CS" → "ATW.CS"
        """
        ticker = ticker.upper().strip()
        if ticker in MOROCCAN_TICKERS:
            return MOROCCAN_TICKERS[ticker]
        if not ticker.endswith(".CS") and "." not in ticker:
            return f"{ticker}.CS"
        return ticker

    def _get_ticker_info(self, ticker: str) -> dict[str, Any]:
        """
        Retourne le dict info() de yfinance avec cache interne TTL.

        Args:
            ticker: Ticker Yahoo Finance.

        Returns:
            Dictionnaire info yfinance.
        """
        now = time.monotonic()
        if ticker in self._info_cache:
            data, ts = self._info_cache[ticker]
            if now - ts < self._cache_ttl:
                self._log.debug("info_cache_hit", ticker=ticker)
                return data

        self._log.info("yfinance_fetch_info", ticker=ticker)
        try:
            info = yf.Ticker(ticker).info
        except Exception as exc:
            self._log.error("yfinance_info_error", ticker=ticker, error=str(exc))
            info = {}

        self._info_cache[ticker] = (info, now)
        return info

    # ── API publique ──────────────────────────────────────────────────────────

    def get_historical(
        self,
        ticker: str,
        period: str = "1y",
        interval: str = "1d",
        auto_adjust: bool = True,
    ) -> pd.DataFrame:
        """
        Récupère les données historiques OHLCV d'un titre marocain.

        Args:
            ticker: Ticker marocain (ex: "ATW.CS" ou "ATW").
            period: Période yfinance (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, max…).
            interval: Intervalle (1d, 1wk, 1mo…).
            auto_adjust: Ajuster pour les splits/dividendes.

        Returns:
            DataFrame pandas avec colonnes [Open, High, Low, Close, Volume].

        Raises:
            ValueError: Si le period ou interval est invalide.
        """
        if period not in VALID_PERIODS:
            raise ValueError(f"Period invalide '{period}'. Valeurs: {VALID_PERIODS}")
        if interval not in VALID_INTERVALS:
            raise ValueError(f"Interval invalide '{interval}'. Valeurs: {VALID_INTERVALS}")

        ticker = self.normalize_ticker(ticker)
        self._log.info(
            "fetch_historical",
            ticker=ticker,
            period=period,
            interval=interval,
        )

        try:
            df = yf.download(
                ticker,
                period=period,
                interval=interval,
                auto_adjust=auto_adjust,
                progress=False,
                show_errors=False,
            )
        except Exception as exc:
            self._log.error(
                "historical_download_error",
                ticker=ticker,
                error=str(exc),
            )
            return pd.DataFrame()

        if df.empty:
            self._log.warning("historical_empty", ticker=ticker)
            return df

        # Nettoyage des colonnes MultiIndex si présent
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
        df.index.name = "Date"
        df.index = pd.to_datetime(df.index)

        self._log.info(
            "historical_fetched",
            ticker=ticker,
            rows=len(df),
            date_from=str(df.index.min().date()) if not df.empty else "n/a",
            date_to=str(df.index.max().date()) if not df.empty else "n/a",
        )
        return df

    def get_realtime(self, ticker: str) -> dict[str, Any]:
        """
        Récupère le prix quasi-temps réel d'un titre (dernière clôture + infos).

        Args:
            ticker: Ticker marocain (ex: "BCP.CS" ou "BCP").

        Returns:
            Dictionnaire avec les clés :
            - ticker, name, price, previous_close, change_pct,
              volume, market_cap, currency, timestamp
        """
        ticker = self.normalize_ticker(ticker)
        self._log.info("fetch_realtime", ticker=ticker)

        info = self._get_ticker_info(ticker)

        price = (
            info.get("currentPrice")
            or info.get("regularMarketPrice")
            or info.get("previousClose")
        )
        prev_close = info.get("previousClose") or info.get("regularMarketPreviousClose")
        volume = info.get("regularMarketVolume") or info.get("volume")
        market_cap = info.get("marketCap")
        name = info.get("shortName") or info.get("longName") or ticker
        currency = info.get("currency", "MAD")

        change_pct: Optional[float] = None
        if price and prev_close and prev_close != 0:
            change_pct = round((price - prev_close) / prev_close * 100, 2)

        result = {
            "ticker": ticker,
            "name": name,
            "price": price,
            "previous_close": prev_close,
            "change_pct": change_pct,
            "volume": volume,
            "market_cap": market_cap,
            "currency": currency,
            "timestamp": datetime.utcnow().isoformat(),
        }

        self._log.info(
            "realtime_fetched",
            ticker=ticker,
            price=price,
            change_pct=change_pct,
        )
        return result

    def get_market_data(self) -> dict[str, Any]:
        """
        Récupère les données de marché globales (indices, devises, matières premières).

        Returns:
            Dictionnaire {symbole: {price, change_pct, timestamp}}.
        """
        self._log.info("fetch_market_data", symbols=list(MARKET_SYMBOLS.keys()))
        results: dict[str, Any] = {}

        for label, symbol in MARKET_SYMBOLS.items():
            try:
                info = self._get_ticker_info(symbol)
                price = (
                    info.get("regularMarketPrice")
                    or info.get("currentPrice")
                    or info.get("previousClose")
                )
                prev = info.get("regularMarketPreviousClose") or info.get("previousClose")
                change_pct: Optional[float] = None
                if price and prev and prev != 0:
                    change_pct = round((price - prev) / prev * 100, 2)

                results[label] = {
                    "symbol": symbol,
                    "price": price,
                    "change_pct": change_pct,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            except Exception as exc:
                self._log.error(
                    "market_data_symbol_error",
                    symbol=symbol,
                    error=str(exc),
                )
                results[label] = {"symbol": symbol, "price": None, "error": str(exc)}

        self._log.info("market_data_fetched", count=len(results))
        return results

    def get_batch_historical(
        self,
        tickers: list[str],
        period: str = "1y",
        interval: str = "1d",
    ) -> dict[str, pd.DataFrame]:
        """
        Télécharge les historiques de plusieurs tickers en une seule requête.

        Args:
            tickers: Liste de tickers marocains.
            period: Période yfinance.
            interval: Intervalle.

        Returns:
            Dict {ticker: DataFrame}.
        """
        normalized = [self.normalize_ticker(t) for t in tickers]
        self._log.info(
            "fetch_batch_historical",
            count=len(normalized),
            period=period,
            interval=interval,
        )

        try:
            raw = yf.download(
                normalized,
                period=period,
                interval=interval,
                auto_adjust=True,
                progress=False,
                group_by="ticker",
                show_errors=False,
            )
        except Exception as exc:
            self._log.error("batch_download_error", error=str(exc))
            return {}

        results: dict[str, pd.DataFrame] = {}
        for ticker in normalized:
            try:
                df = raw[ticker][["Open", "High", "Low", "Close", "Volume"]].dropna(how="all")
                df.index = pd.to_datetime(df.index)
                results[ticker] = df
            except (KeyError, TypeError):
                self._log.warning("batch_ticker_missing", ticker=ticker)

        self._log.info("batch_historical_fetched", count=len(results))
        return results
