"""
BoursaScraper — scraping des données de la Bourse de Casablanca.

Cible : https://www.casablanca-bourse.com
Fonctionnalités :
- Récupération de l'indice MASI
- Liste des actions cotées
- Prix d'une action (cours en temps réel)
- Données historiques journalières
- Retry automatique avec exponential backoff
- Rate limiting intégré
- Logging structuré (structlog)
"""

from __future__ import annotations

import time
import random
import logging
from datetime import date, datetime
from typing import Any, Optional
from dataclasses import dataclass, field

import requests
import structlog
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger: structlog.BoundLogger = structlog.get_logger(__name__)

# ── Constantes ────────────────────────────────────────────────────────────────

BASE_URL = "https://www.casablanca-bourse.com"

# Endpoints connus (à ajuster si le site évolue)
ENDPOINTS = {
    "masi_index": "/bourseweb/resume-indice.aspx?IdIndice=MSI20&Plage=1",
    "stock_list": "/bourseweb/Cours.aspx",
    "stock_quote": "/bourseweb/cours-detail.aspx",
    "historical": "/bourseweb/historique-cours.aspx",
}

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr-MA,fr;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

# Rate limiting : délai minimum entre deux requêtes (secondes)
RATE_LIMIT_DELAY: float = 1.0
# Jitter max supplémentaire (secondes)
RATE_LIMIT_JITTER: float = 0.5

# Retry
MAX_RETRIES: int = 5
BACKOFF_BASE: float = 2.0   # facteur de backoff (2^attempt)
BACKOFF_CAP: float = 60.0   # délai max en secondes


# ── Dataclasses de résultat ───────────────────────────────────────────────────

@dataclass
class MasiIndex:
    """Valeur courante de l'indice MASI."""
    value: float
    variation: float        # variation en %
    volume: Optional[float]
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class StockInfo:
    """Informations basiques sur un titre coté."""
    ticker: str
    name: str
    sector: Optional[str] = None
    isin: Optional[str] = None


@dataclass
class StockPrice:
    """Prix courant d'un titre."""
    ticker: str
    price: float
    variation: float        # variation en %
    volume: Optional[float]
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class DailyBar:
    """OHLCV journalier d'un titre."""
    ticker: str
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float


# ── Scraper principal ─────────────────────────────────────────────────────────

class BoursaScraper:
    """
    Scraper pour la Bourse de Casablanca.

    Usage::

        scraper = BoursaScraper()
        masi = scraper.get_masi_index()
        stocks = scraper.get_stock_list()
        price  = scraper.get_stock_price("ATW")
        bars   = scraper.get_daily_data("ATW", date(2024, 1, 1), date(2024, 3, 31))
    """

    def __init__(
        self,
        base_url: str = BASE_URL,
        rate_limit_delay: float = RATE_LIMIT_DELAY,
        rate_limit_jitter: float = RATE_LIMIT_JITTER,
        max_retries: int = MAX_RETRIES,
        timeout: int = 30,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.rate_limit_delay = rate_limit_delay
        self.rate_limit_jitter = rate_limit_jitter
        self.max_retries = max_retries
        self.timeout = timeout
        self._last_request_time: float = 0.0

        self._session = self._build_session()
        self._log = logger.bind(scraper="BoursaScraper")

    # ── Session HTTP ──────────────────────────────────────────────────────────

    def _build_session(self) -> requests.Session:
        """Construit une session requests avec retry transport."""
        session = requests.Session()
        session.headers.update(DEFAULT_HEADERS)

        retry_strategy = Retry(
            total=self.max_retries,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST"],
            backoff_factor=BACKOFF_BASE,
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    # ── Rate Limiting ─────────────────────────────────────────────────────────

    def _wait_rate_limit(self) -> None:
        """Attend le délai minimum entre deux requêtes + jitter aléatoire."""
        elapsed = time.monotonic() - self._last_request_time
        wait = self.rate_limit_delay + random.uniform(0, self.rate_limit_jitter)
        remaining = wait - elapsed
        if remaining > 0:
            self._log.debug("rate_limit_wait", seconds=round(remaining, 2))
            time.sleep(remaining)

    # ── Requête HTTP avec retry manuel ───────────────────────────────────────

    def _get(
        self,
        url: str,
        params: Optional[dict[str, Any]] = None,
        attempt: int = 0,
    ) -> requests.Response:
        """
        Effectue un GET avec exponential backoff manuel en plus du retry transport.

        Args:
            url: URL complète ou chemin relatif.
            params: Paramètres query-string.
            attempt: Numéro de tentative actuelle (récursion interne).

        Returns:
            requests.Response

        Raises:
            requests.HTTPError: Après épuisement des tentatives.
        """
        if not url.startswith("http"):
            url = self.base_url + url

        self._wait_rate_limit()

        try:
            self._log.info("http_get", url=url, attempt=attempt)
            resp = self._session.get(url, params=params, timeout=self.timeout)
            self._last_request_time = time.monotonic()

            if resp.status_code == 429 and attempt < self.max_retries:
                delay = min(BACKOFF_CAP, BACKOFF_BASE ** attempt + random.uniform(0, 1))
                self._log.warning(
                    "rate_limited",
                    status=resp.status_code,
                    retry_in=delay,
                    attempt=attempt,
                )
                time.sleep(delay)
                return self._get(url, params=params, attempt=attempt + 1)

            resp.raise_for_status()
            return resp

        except requests.ConnectionError as exc:
            if attempt < self.max_retries:
                delay = min(BACKOFF_CAP, BACKOFF_BASE ** attempt)
                self._log.warning(
                    "connection_error",
                    error=str(exc),
                    retry_in=delay,
                    attempt=attempt,
                )
                time.sleep(delay)
                return self._get(url, params=params, attempt=attempt + 1)
            self._log.error("max_retries_exceeded", url=url)
            raise

    # ── Parse helpers ─────────────────────────────────────────────────────────

    @staticmethod
    def _parse_float(text: str) -> Optional[float]:
        """Convertit une chaîne formatée en float (gère virgule et espaces)."""
        try:
            return float(
                text.strip()
                .replace("\xa0", "")
                .replace(" ", "")
                .replace(",", ".")
                .replace("%", "")
            )
        except (ValueError, AttributeError):
            return None

    @staticmethod
    def _parse_date(text: str) -> Optional[date]:
        """Convertit une date DD/MM/YYYY en objet date."""
        for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(text.strip(), fmt).date()
            except ValueError:
                continue
        return None

    # ── API publique ──────────────────────────────────────────────────────────

    def get_masi_index(self) -> MasiIndex:
        """
        Récupère la valeur courante de l'indice MASI.

        Returns:
            MasiIndex avec valeur, variation et volume.

        Raises:
            ValueError: Si les données ne peuvent pas être extraites.
        """
        self._log.info("fetch_masi_index")
        resp = self._get(ENDPOINTS["masi_index"])
        soup = BeautifulSoup(resp.text, "html.parser")

        # ── Extraction (sélecteurs à ajuster selon DOM réel) ─────────────────
        # Stratégie : chercher les balises span/td contenant la valeur MASI
        value: Optional[float] = None
        variation: Optional[float] = None
        volume: Optional[float] = None

        # Tentative 1 : table de résumé
        summary_table = soup.find("table", {"id": "tblIndice"})
        if summary_table is None:
            summary_table = soup.find("table", class_="tbl-indice")

        if summary_table:
            rows = summary_table.find_all("tr")
            for row in rows:
                cells = row.find_all("td")
                if len(cells) >= 2:
                    label = cells[0].get_text(strip=True).lower()
                    val_text = cells[1].get_text(strip=True)
                    if "valeur" in label or "clôture" in label or "cours" in label:
                        value = self._parse_float(val_text)
                    elif "variation" in label:
                        variation = self._parse_float(val_text)
                    elif "volume" in label:
                        volume = self._parse_float(val_text)

        # Tentative 2 : span avec classe spécifique (fallback)
        if value is None:
            for tag in soup.find_all(["span", "div", "td"]):
                txt = tag.get_text(strip=True)
                # Le MASI est typiquement autour de 12000–15000
                parsed = self._parse_float(txt)
                if parsed and 5000 < parsed < 30000:
                    value = parsed
                    break

        if value is None:
            raise ValueError("Impossible d'extraire la valeur MASI depuis la page.")

        result = MasiIndex(
            value=value,
            variation=variation or 0.0,
            volume=volume,
        )
        self._log.info(
            "masi_index_fetched",
            value=result.value,
            variation=result.variation,
        )
        return result

    def get_stock_list(self) -> list[StockInfo]:
        """
        Récupère la liste complète des actions cotées à la Bourse de Casablanca.

        Returns:
            Liste de StockInfo (ticker, nom, secteur, ISIN).
        """
        self._log.info("fetch_stock_list")
        resp = self._get(ENDPOINTS["stock_list"])
        soup = BeautifulSoup(resp.text, "html.parser")

        stocks: list[StockInfo] = []

        # Chercher la table principale des cours
        table = soup.find("table", {"id": "tblCours"})
        if table is None:
            table = soup.find("table", class_="table-cours")
        if table is None:
            # Fallback : première grande table
            tables = soup.find_all("table")
            table = max(tables, key=lambda t: len(t.find_all("tr")), default=None)

        if table is None:
            self._log.warning("stock_list_table_not_found")
            return stocks

        rows = table.find_all("tr")[1:]  # skip header
        for row in rows:
            cells = row.find_all("td")
            if len(cells) < 2:
                continue
            ticker = cells[0].get_text(strip=True)
            name = cells[1].get_text(strip=True) if len(cells) > 1 else ""
            sector = cells[2].get_text(strip=True) if len(cells) > 2 else None
            isin = cells[3].get_text(strip=True) if len(cells) > 3 else None

            if ticker:
                stocks.append(StockInfo(
                    ticker=ticker,
                    name=name,
                    sector=sector,
                    isin=isin,
                ))

        self._log.info("stock_list_fetched", count=len(stocks))
        return stocks

    def get_stock_price(self, ticker: str) -> StockPrice:
        """
        Récupère le prix courant d'une action.

        Args:
            ticker: Code mnémonique du titre (ex: "ATW", "BCP", "IAM").

        Returns:
            StockPrice avec prix, variation et volume.

        Raises:
            ValueError: Si le titre n'est pas trouvé.
        """
        self._log.info("fetch_stock_price", ticker=ticker)
        resp = self._get(
            ENDPOINTS["stock_quote"],
            params={"code": ticker},
        )
        soup = BeautifulSoup(resp.text, "html.parser")

        price: Optional[float] = None
        variation: Optional[float] = None
        volume: Optional[float] = None

        # Table de détail du titre
        detail_table = soup.find("table", {"id": "tblCoursDet"})
        if detail_table is None:
            detail_table = soup.find("table", class_="tbl-cours-detail")

        if detail_table:
            rows = detail_table.find_all("tr")
            for row in rows:
                cells = row.find_all("td")
                if len(cells) >= 2:
                    label = cells[0].get_text(strip=True).lower()
                    val_text = cells[-1].get_text(strip=True)
                    if any(k in label for k in ["cours", "dernier", "prix", "clôture"]):
                        price = self._parse_float(val_text)
                    elif "variation" in label:
                        variation = self._parse_float(val_text)
                    elif "volume" in label:
                        volume = self._parse_float(val_text)

        # Fallback : span avec data-ticker
        if price is None:
            tag = soup.find(attrs={"data-ticker": ticker})
            if tag:
                price = self._parse_float(tag.get_text(strip=True))

        if price is None:
            raise ValueError(f"Prix introuvable pour le ticker '{ticker}'.")

        result = StockPrice(
            ticker=ticker,
            price=price,
            variation=variation or 0.0,
            volume=volume,
        )
        self._log.info("stock_price_fetched", ticker=ticker, price=price)
        return result

    def get_daily_data(
        self,
        ticker: str,
        date_from: date,
        date_to: date,
    ) -> list[DailyBar]:
        """
        Récupère les données historiques journalières (OHLCV) d'un titre.

        Args:
            ticker: Code mnémonique du titre.
            date_from: Date de début (incluse).
            date_to: Date de fin (incluse).

        Returns:
            Liste de DailyBar triée par date croissante.
        """
        self._log.info(
            "fetch_daily_data",
            ticker=ticker,
            date_from=str(date_from),
            date_to=str(date_to),
        )
        resp = self._get(
            ENDPOINTS["historical"],
            params={
                "code": ticker,
                "DateDeb": date_from.strftime("%d/%m/%Y"),
                "DateFin": date_to.strftime("%d/%m/%Y"),
            },
        )
        soup = BeautifulSoup(resp.text, "html.parser")

        bars: list[DailyBar] = []

        hist_table = soup.find("table", {"id": "tblHistorique"})
        if hist_table is None:
            hist_table = soup.find("table", class_="tbl-historique")
        if hist_table is None:
            tables = soup.find_all("table")
            hist_table = next(
                (t for t in tables if len(t.find_all("tr")) > 5), None
            )

        if hist_table is None:
            self._log.warning("historical_table_not_found", ticker=ticker)
            return bars

        rows = hist_table.find_all("tr")[1:]  # skip header
        for row in rows:
            cells = row.find_all("td")
            if len(cells) < 6:
                continue

            bar_date = self._parse_date(cells[0].get_text(strip=True))
            open_ = self._parse_float(cells[1].get_text(strip=True))
            high = self._parse_float(cells[2].get_text(strip=True))
            low = self._parse_float(cells[3].get_text(strip=True))
            close = self._parse_float(cells[4].get_text(strip=True))
            volume = self._parse_float(cells[5].get_text(strip=True))

            if None in (bar_date, open_, high, low, close, volume):
                continue

            bars.append(DailyBar(
                ticker=ticker,
                date=bar_date,       # type: ignore[arg-type]
                open=open_,          # type: ignore[arg-type]
                high=high,           # type: ignore[arg-type]
                low=low,             # type: ignore[arg-type]
                close=close,         # type: ignore[arg-type]
                volume=volume,       # type: ignore[arg-type]
            ))

        bars.sort(key=lambda b: b.date)
        self._log.info("daily_data_fetched", ticker=ticker, bars=len(bars))
        return bars

    def close(self) -> None:
        """Libère la session HTTP."""
        self._session.close()

    def __enter__(self) -> "BoursaScraper":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()
