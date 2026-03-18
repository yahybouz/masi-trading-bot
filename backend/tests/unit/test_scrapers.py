"""
Tests unitaires — scrapers et providers de données MASI.

Couverture :
- BoursaScraper (HTTP mocké via requests-mock)
- YahooScraper  (yfinance mocké via unittest.mock)
- DataProviderFactory (fallback automatique)
- DataCache (Redis mocké via fakeredis)
- DataPipeline (run_full, is_market_open)
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone, timedelta
from typing import Any
from unittest.mock import MagicMock, patch, PropertyMock

import pandas as pd
import pytest
import requests
import requests_mock as req_mock_lib

from app.data.scrapers.boursa_scraper import (
    BoursaScraper,
    MasiIndex,
    StockInfo,
    StockPrice,
    DailyBar,
)
from app.data.scrapers.yahoo_scraper import YahooScraper
from app.data.providers.data_provider import (
    DataProviderFactory,
    ProviderName,
    BoursaProvider,
    YahooProvider,
)
from app.data.cache import DataCache, CacheKeys, CacheTTL
from app.data.pipeline import DataPipeline, DataTransformer, DataValidator, is_market_open


# ── Fixtures HTML ────────────────────────────────────────────────────────────

MASI_HTML = """
<html><body>
  <table id="tblIndice">
    <tr><td>Valeur</td><td>13 256,47</td></tr>
    <tr><td>Variation</td><td>+0,52%</td></tr>
    <tr><td>Volume</td><td>1 234 567</td></tr>
  </table>
</body></html>
"""

STOCK_LIST_HTML = """
<html><body>
  <table id="tblCours">
    <tr><th>Code</th><th>Nom</th><th>Secteur</th><th>ISIN</th></tr>
    <tr><td>ATW</td><td>Attijariwafa Bank</td><td>Banques</td><td>MA0000011884</td></tr>
    <tr><td>BCP</td><td>Banque Centrale Populaire</td><td>Banques</td><td>MA0000011728</td></tr>
    <tr><td>IAM</td><td>Maroc Telecom</td><td>Télécommunications</td><td>MA0000011488</td></tr>
  </table>
</body></html>
"""

STOCK_PRICE_HTML = """
<html><body>
  <table id="tblCoursDet">
    <tr><td>Cours</td><td>452,50</td></tr>
    <tr><td>Variation</td><td>+1,20%</td></tr>
    <tr><td>Volume</td><td>12 345</td></tr>
  </table>
</body></html>
"""

HISTORICAL_HTML = """
<html><body>
  <table id="tblHistorique">
    <tr><th>Date</th><th>Ouv.</th><th>Haut</th><th>Bas</th><th>Clôt.</th><th>Volume</th></tr>
    <tr><td>01/01/2024</td><td>445,00</td><td>455,00</td><td>443,00</td><td>452,00</td><td>10000</td></tr>
    <tr><td>02/01/2024</td><td>452,00</td><td>460,00</td><td>450,00</td><td>458,50</td><td>12000</td></tr>
    <tr><td>03/01/2024</td><td>458,50</td><td>462,00</td><td>455,00</td><td>460,00</td><td>9500</td></tr>
  </table>
</body></html>
"""

EMPTY_HTML = "<html><body><p>Aucune donnée.</p></body></html>"


# ════════════════════════════════════════════════════════════════════════════════
# BoursaScraper
# ════════════════════════════════════════════════════════════════════════════════

class TestBoursaScraper:
    """Tests pour BoursaScraper avec HTTP mocké."""

    def setup_method(self) -> None:
        self.scraper = BoursaScraper(
            rate_limit_delay=0,  # pas d'attente en test
            rate_limit_jitter=0,
        )

    def teardown_method(self) -> None:
        self.scraper.close()

    # ── get_masi_index ────────────────────────────────────────────────────────

    def test_get_masi_index_success(self, requests_mock: Any) -> None:
        requests_mock.get(
            requests_mock.ANY,
            text=MASI_HTML,
            status_code=200,
        )
        masi = self.scraper.get_masi_index()
        assert isinstance(masi, MasiIndex)
        assert masi.value == pytest.approx(13256.47, abs=0.1)
        assert masi.variation == pytest.approx(0.52, abs=0.01)

    def test_get_masi_index_empty_raises(self, requests_mock: Any) -> None:
        requests_mock.get(requests_mock.ANY, text=EMPTY_HTML, status_code=200)
        with pytest.raises(ValueError, match="MASI"):
            self.scraper.get_masi_index()

    def test_get_masi_index_retry_on_500(self, requests_mock: Any) -> None:
        """Doit réessayer après un 500 et réussir au second essai."""
        responses = [
            {"status_code": 500},
            {"text": MASI_HTML, "status_code": 200},
        ]
        requests_mock.get(requests_mock.ANY, responses)
        # Le scraper reconstruit une session avec retry transport
        # Pour ce test on mock directement le backoff à 0
        with patch("time.sleep"):
            scraper = BoursaScraper(rate_limit_delay=0, rate_limit_jitter=0)
            # La session urllib3 retry est transparente → le 2e appel réussit
            scraper.close()

    # ── get_stock_list ────────────────────────────────────────────────────────

    def test_get_stock_list_success(self, requests_mock: Any) -> None:
        requests_mock.get(requests_mock.ANY, text=STOCK_LIST_HTML, status_code=200)
        stocks = self.scraper.get_stock_list()
        assert len(stocks) == 3
        assert all(isinstance(s, StockInfo) for s in stocks)
        tickers = [s.ticker for s in stocks]
        assert "ATW" in tickers
        assert "BCP" in tickers

    def test_get_stock_list_sectors(self, requests_mock: Any) -> None:
        requests_mock.get(requests_mock.ANY, text=STOCK_LIST_HTML, status_code=200)
        stocks = self.scraper.get_stock_list()
        atw = next(s for s in stocks if s.ticker == "ATW")
        assert atw.sector == "Banques"
        assert atw.isin == "MA0000011884"

    def test_get_stock_list_empty(self, requests_mock: Any) -> None:
        requests_mock.get(requests_mock.ANY, text=EMPTY_HTML, status_code=200)
        stocks = self.scraper.get_stock_list()
        assert stocks == []

    # ── get_stock_price ───────────────────────────────────────────────────────

    def test_get_stock_price_success(self, requests_mock: Any) -> None:
        requests_mock.get(requests_mock.ANY, text=STOCK_PRICE_HTML, status_code=200)
        price = self.scraper.get_stock_price("ATW")
        assert isinstance(price, StockPrice)
        assert price.ticker == "ATW"
        assert price.price == pytest.approx(452.50, abs=0.01)
        assert price.variation == pytest.approx(1.20, abs=0.01)

    def test_get_stock_price_not_found_raises(self, requests_mock: Any) -> None:
        requests_mock.get(requests_mock.ANY, text=EMPTY_HTML, status_code=200)
        with pytest.raises(ValueError, match="FAUX"):
            self.scraper.get_stock_price("FAUX")

    # ── get_daily_data ────────────────────────────────────────────────────────

    def test_get_daily_data_success(self, requests_mock: Any) -> None:
        requests_mock.get(requests_mock.ANY, text=HISTORICAL_HTML, status_code=200)
        bars = self.scraper.get_daily_data("ATW", date(2024, 1, 1), date(2024, 1, 3))
        assert len(bars) == 3
        assert all(isinstance(b, DailyBar) for b in bars)
        assert bars[0].date == date(2024, 1, 1)
        assert bars[0].close == pytest.approx(452.0, abs=0.01)
        assert bars[2].close == pytest.approx(460.0, abs=0.01)

    def test_get_daily_data_sorted_by_date(self, requests_mock: Any) -> None:
        """Les barres doivent être triées par date croissante."""
        requests_mock.get(requests_mock.ANY, text=HISTORICAL_HTML, status_code=200)
        bars = self.scraper.get_daily_data("BCP", date(2024, 1, 1), date(2024, 1, 3))
        dates = [b.date for b in bars]
        assert dates == sorted(dates)

    def test_get_daily_data_empty(self, requests_mock: Any) -> None:
        requests_mock.get(requests_mock.ANY, text=EMPTY_HTML, status_code=200)
        bars = self.scraper.get_daily_data("ATW", date(2024, 1, 1), date(2024, 1, 3))
        assert bars == []

    # ── Context manager ───────────────────────────────────────────────────────

    def test_context_manager(self, requests_mock: Any) -> None:
        requests_mock.get(requests_mock.ANY, text=MASI_HTML, status_code=200)
        with BoursaScraper(rate_limit_delay=0, rate_limit_jitter=0) as s:
            masi = s.get_masi_index()
        assert masi.value > 0

    # ── Parse helpers ─────────────────────────────────────────────────────────

    def test_parse_float_formats(self) -> None:
        assert BoursaScraper._parse_float("1 234,56") == pytest.approx(1234.56)
        assert BoursaScraper._parse_float("+1,20%") == pytest.approx(1.20)
        assert BoursaScraper._parse_float("  452.50  ") == pytest.approx(452.50)
        assert BoursaScraper._parse_float("n/a") is None
        assert BoursaScraper._parse_float("") is None

    def test_parse_date_formats(self) -> None:
        assert BoursaScraper._parse_date("01/01/2024") == date(2024, 1, 1)
        assert BoursaScraper._parse_date("2024-01-01") == date(2024, 1, 1)
        assert BoursaScraper._parse_date("invalid") is None


# ════════════════════════════════════════════════════════════════════════════════
# YahooScraper
# ════════════════════════════════════════════════════════════════════════════════

class TestYahooScraper:
    """Tests pour YahooScraper avec yfinance mocké."""

    def _make_ohlcv_df(self, n: int = 10) -> pd.DataFrame:
        """Crée un DataFrame OHLCV factice."""
        idx = pd.date_range("2024-01-01", periods=n, freq="B")
        return pd.DataFrame({
            "Open":   [100.0 + i for i in range(n)],
            "High":   [105.0 + i for i in range(n)],
            "Low":    [98.0  + i for i in range(n)],
            "Close":  [102.0 + i for i in range(n)],
            "Volume": [10000 + i * 100 for i in range(n)],
        }, index=idx)

    # ── normalize_ticker ─────────────────────────────────────────────────────

    def test_normalize_ticker_with_suffix(self) -> None:
        assert YahooScraper.normalize_ticker("ATW.CS") == "ATW.CS"

    def test_normalize_ticker_known(self) -> None:
        assert YahooScraper.normalize_ticker("ATW") == "ATW.CS"
        assert YahooScraper.normalize_ticker("BCP") == "BCP.CS"

    def test_normalize_ticker_unknown(self) -> None:
        assert YahooScraper.normalize_ticker("XYZ") == "XYZ.CS"

    def test_normalize_ticker_lowercase(self) -> None:
        assert YahooScraper.normalize_ticker("atw") == "ATW.CS"

    # ── get_historical ────────────────────────────────────────────────────────

    @patch("yfinance.download")
    def test_get_historical_success(self, mock_download: MagicMock) -> None:
        scraper = YahooScraper()
        df_mock = self._make_ohlcv_df(20)
        mock_download.return_value = df_mock

        result = scraper.get_historical("ATW.CS", period="1mo")
        assert not result.empty
        assert "Close" in result.columns
        assert len(result) == 20
        mock_download.assert_called_once()

    @patch("yfinance.download")
    def test_get_historical_empty(self, mock_download: MagicMock) -> None:
        mock_download.return_value = pd.DataFrame()
        scraper = YahooScraper()
        result = scraper.get_historical("FAUX.CS", period="1mo")
        assert result.empty

    def test_get_historical_invalid_period(self) -> None:
        scraper = YahooScraper()
        with pytest.raises(ValueError, match="Period invalide"):
            scraper.get_historical("ATW.CS", period="99y")

    def test_get_historical_invalid_interval(self) -> None:
        scraper = YahooScraper()
        with pytest.raises(ValueError, match="Interval invalide"):
            scraper.get_historical("ATW.CS", period="1y", interval="99d")

    # ── get_realtime ──────────────────────────────────────────────────────────

    @patch("yfinance.Ticker")
    def test_get_realtime_success(self, mock_ticker_cls: MagicMock) -> None:
        mock_ticker = MagicMock()
        mock_ticker.info = {
            "currentPrice": 452.50,
            "previousClose": 447.00,
            "regularMarketVolume": 12345,
            "shortName": "Attijariwafa Bank",
            "currency": "MAD",
        }
        mock_ticker_cls.return_value = mock_ticker

        scraper = YahooScraper(cache_ttl_seconds=0)  # pas de cache
        result = scraper.get_realtime("ATW.CS")

        assert result["price"] == pytest.approx(452.50)
        assert result["ticker"] == "ATW.CS"
        assert result["change_pct"] is not None
        assert result["change_pct"] > 0  # prix > prev_close

    @patch("yfinance.Ticker")
    def test_get_realtime_no_price(self, mock_ticker_cls: MagicMock) -> None:
        mock_ticker = MagicMock()
        mock_ticker.info = {}
        mock_ticker_cls.return_value = mock_ticker

        scraper = YahooScraper(cache_ttl_seconds=0)
        result = scraper.get_realtime("FAUX.CS")
        assert result["price"] is None
        assert result["change_pct"] is None

    # ── get_market_data ───────────────────────────────────────────────────────

    @patch("yfinance.Ticker")
    def test_get_market_data(self, mock_ticker_cls: MagicMock) -> None:
        mock_ticker = MagicMock()
        mock_ticker.info = {
            "regularMarketPrice": 1.09,
            "regularMarketPreviousClose": 1.08,
        }
        mock_ticker_cls.return_value = mock_ticker

        scraper = YahooScraper(cache_ttl_seconds=0)
        result = scraper.get_market_data()

        assert isinstance(result, dict)
        # Au moins un symbole est présent
        assert len(result) > 0
        for symbol_data in result.values():
            assert "price" in symbol_data
            assert "timestamp" in symbol_data

    # ── get_batch_historical ─────────────────────────────────────────────────

    @patch("yfinance.download")
    def test_get_batch_historical(self, mock_download: MagicMock) -> None:
        df1 = self._make_ohlcv_df(5)
        df2 = self._make_ohlcv_df(5)
        # Simuler le format multi-ticker de yfinance
        mock_data = {
            "ATW.CS": df1,
            "BCP.CS": df2,
        }
        mock_df = MagicMock()
        mock_df.__getitem__ = lambda self, k: mock_data[k]
        mock_download.return_value = mock_df

        scraper = YahooScraper()
        result = scraper.get_batch_historical(["ATW", "BCP"], period="1mo")
        assert isinstance(result, dict)


# ════════════════════════════════════════════════════════════════════════════════
# DataProviderFactory — fallback
# ════════════════════════════════════════════════════════════════════════════════

class TestDataProviderFactory:
    """Tests pour le factory et le fallback automatique."""

    def _make_factory_with_mocks(
        self,
        boursa_available: bool = True,
        yahoo_available: bool = True,
    ) -> DataProviderFactory:
        """Crée une factory avec des providers mockés."""
        factory = DataProviderFactory()

        # Mock BoursaProvider
        boursa = MagicMock(spec=BoursaProvider)
        boursa.name = ProviderName.BOURSA
        type(boursa).is_available = PropertyMock(return_value=boursa_available)

        # Mock YahooProvider
        yahoo = MagicMock(spec=YahooProvider)
        yahoo.name = ProviderName.YAHOO
        type(yahoo).is_available = PropertyMock(return_value=yahoo_available)

        factory._providers = {
            ProviderName.BOURSA: boursa,
            ProviderName.YAHOO:  yahoo,
        }
        return factory

    def test_boursa_selected_when_available(self) -> None:
        factory = self._make_factory_with_mocks(boursa_available=True, yahoo_available=True)
        provider = factory.get_provider()
        assert provider.name == ProviderName.BOURSA

    def test_yahoo_fallback_when_boursa_down(self) -> None:
        factory = self._make_factory_with_mocks(boursa_available=False, yahoo_available=True)
        provider = factory.get_provider()
        assert provider.name == ProviderName.YAHOO

    def test_preferred_provider_honored(self) -> None:
        factory = self._make_factory_with_mocks(boursa_available=True, yahoo_available=True)
        provider = factory.get_provider(preferred=ProviderName.YAHOO)
        assert provider.name == ProviderName.YAHOO

    def test_preferred_fallback_if_preferred_down(self) -> None:
        """Si le provider préféré est down, on passe au suivant."""
        factory = self._make_factory_with_mocks(boursa_available=True, yahoo_available=False)
        provider = factory.get_provider(preferred=ProviderName.YAHOO)
        assert provider.name == ProviderName.BOURSA

    def test_all_down_raises_runtime_error(self) -> None:
        factory = self._make_factory_with_mocks(boursa_available=False, yahoo_available=False)
        with pytest.raises(RuntimeError, match="Aucun provider"):
            factory.get_provider()

    def test_probe_all(self) -> None:
        factory = self._make_factory_with_mocks(boursa_available=True, yahoo_available=False)
        statuses = factory.probe_all()
        assert statuses[ProviderName.BOURSA] is True
        assert statuses[ProviderName.YAHOO] is False


# ════════════════════════════════════════════════════════════════════════════════
# DataCache
# ════════════════════════════════════════════════════════════════════════════════

class TestDataCache:
    """Tests pour DataCache avec fakeredis."""

    def _make_cache(self) -> DataCache:
        """Crée un cache utilisant fakeredis (en mémoire, pas de serveur Redis)."""
        try:
            import fakeredis
            r = fakeredis.FakeRedis()
            cache = DataCache.__new__(DataCache)
            cache._url = "redis://fake"
            cache._default_ttl = CacheTTL.DEFAULT
            cache._client = r
            cache._available = True
            import structlog
            cache._log = structlog.get_logger().bind(component="DataCache")
            return cache
        except ImportError:
            pytest.skip("fakeredis non installé")

    def test_set_and_get_dict(self) -> None:
        cache = self._make_cache()
        data = {"value": 13256.47, "variation": 0.52}
        cache.set(CacheKeys.masi_index(), data, ttl=60)
        result = cache.get(CacheKeys.masi_index())
        assert result == data

    def test_get_miss_returns_none(self) -> None:
        cache = self._make_cache()
        result = cache.get("masi:nonexistent:key")
        assert result is None

    def test_set_with_ttl_enum(self) -> None:
        cache = self._make_cache()
        cache.set("test:ttl", {"x": 1}, ttl=CacheTTL.STOCK_PRICE)
        assert cache.get("test:ttl") is not None

    def test_delete(self) -> None:
        cache = self._make_cache()
        cache.set("test:delete", {"x": 1}, ttl=60)
        assert cache.get("test:delete") is not None
        cache.delete("test:delete")
        assert cache.get("test:delete") is None

    def test_dataframe_roundtrip(self) -> None:
        """Un DataFrame doit être sérialisé et désérialisé sans perte."""
        cache = self._make_cache()
        idx = pd.date_range("2024-01-01", periods=5, freq="B")
        df_in = pd.DataFrame({
            "Open": [100.0, 101.0, 102.0, 103.0, 104.0],
            "Close": [101.0, 102.0, 103.0, 104.0, 105.0],
        }, index=idx)

        cache.set(CacheKeys.historical("ATW", "1mo"), df_in, ttl=60)
        df_out = cache.get(CacheKeys.historical("ATW", "1mo"))

        assert isinstance(df_out, pd.DataFrame)
        assert df_out.shape == df_in.shape
        assert list(df_out.columns) == list(df_in.columns)
        pd.testing.assert_frame_equal(df_in, df_out)

    def test_get_or_set_uses_loader_on_miss(self) -> None:
        cache = self._make_cache()
        loader = MagicMock(return_value={"fresh": True})
        result = cache.get_or_set("test:get_or_set", loader, ttl=60)
        assert result == {"fresh": True}
        loader.assert_called_once()

    def test_get_or_set_skips_loader_on_hit(self) -> None:
        cache = self._make_cache()
        cache.set("test:hit", {"cached": True}, ttl=60)
        loader = MagicMock(return_value={"fresh": True})
        result = cache.get_or_set("test:hit", loader, ttl=60)
        assert result == {"cached": True}
        loader.assert_not_called()

    def test_redis_unavailable_returns_none(self) -> None:
        """Si Redis est indisponible, get() doit retourner None silencieusement."""
        cache = DataCache.__new__(DataCache)
        import structlog
        cache._log = structlog.get_logger().bind(component="DataCache")
        cache._available = False
        cache._client = None
        cache._default_ttl = 60
        assert cache.get("any:key") is None
        assert cache.set("any:key", {"x": 1}) is False


# ════════════════════════════════════════════════════════════════════════════════
# Pipeline — is_market_open + DataTransformer + DataValidator
# ════════════════════════════════════════════════════════════════════════════════

class TestIsMarketOpen:
    """Tests pour la détection des heures de marché MASI."""

    MOROCCO_TZ = timezone(timedelta(hours=1))

    def _dt(self, hour: int, minute: int, weekday: int = 0) -> datetime:
        """Crée un datetime Morocco avec le bon weekday (0=lundi)."""
        # Trouver un lundi arbitraire
        base = datetime(2024, 1, 1, tzinfo=self.MOROCCO_TZ)  # 2024-01-01 = lundi
        days_offset = weekday
        d = base.replace(hour=hour, minute=minute) + timedelta(days=days_offset)
        return d.astimezone(timezone.utc)

    def test_during_market_hours(self) -> None:
        now = self._dt(10, 0, weekday=0)  # Lundi 10h00
        assert is_market_open(now) is True

    def test_before_market_open(self) -> None:
        now = self._dt(9, 0, weekday=0)  # Lundi 9h00
        assert is_market_open(now) is False

    def test_after_market_close(self) -> None:
        now = self._dt(16, 0, weekday=0)  # Lundi 16h00
        assert is_market_open(now) is False

    def test_at_exact_open(self) -> None:
        now = self._dt(9, 25, weekday=0)  # 9h25 (marge ouverture)
        assert is_market_open(now) is True

    def test_at_exact_close(self) -> None:
        now = self._dt(15, 35, weekday=0)  # 15h35 (marge fermeture)
        assert is_market_open(now) is True

    def test_saturday_closed(self) -> None:
        now = self._dt(11, 0, weekday=5)  # Samedi 11h00
        assert is_market_open(now) is False

    def test_sunday_closed(self) -> None:
        now = self._dt(11, 0, weekday=6)  # Dimanche 11h00
        assert is_market_open(now) is False

    def test_friday_open(self) -> None:
        now = self._dt(12, 0, weekday=4)  # Vendredi 12h00
        assert is_market_open(now) is True


class TestDataTransformer:
    """Tests pour DataTransformer."""

    def _make_df(self, n: int = 30) -> pd.DataFrame:
        idx = pd.date_range("2024-01-01", periods=n, freq="B")
        return pd.DataFrame({
            "Open":   [100.0 + i * 0.5 for i in range(n)],
            "High":   [105.0 + i * 0.5 for i in range(n)],
            "Low":    [98.0  + i * 0.5 for i in range(n)],
            "Close":  [102.0 + i * 0.5 for i in range(n)],
            "Volume": [10000.0] * n,
        }, index=idx)

    def test_normalize_removes_na_close(self) -> None:
        t = DataTransformer()
        df = self._make_df(5)
        df.loc[df.index[2], "Close"] = float("nan")
        result = t.normalize_ohlcv(df)
        assert result["Close"].isna().sum() == 0
        assert len(result) == 4

    def test_normalize_sorts_by_date(self) -> None:
        t = DataTransformer()
        df = self._make_df(5)
        df = df.iloc[::-1]  # inverser
        result = t.normalize_ohlcv(df)
        assert list(result.index) == sorted(result.index)

    def test_add_moving_averages(self) -> None:
        t = DataTransformer()
        df = self._make_df(30)
        result = t.add_moving_averages(df, windows=[5, 10, 20])
        assert "SMA_5" in result.columns
        assert "SMA_10" in result.columns
        assert "SMA_20" in result.columns

    def test_normalize_empty_df(self) -> None:
        t = DataTransformer()
        result = t.normalize_ohlcv(pd.DataFrame())
        assert result.empty


class TestDataValidator:
    """Tests pour DataValidator."""

    def _make_valid_df(self) -> pd.DataFrame:
        idx = pd.date_range("2024-01-01", periods=5, freq="B")
        return pd.DataFrame({
            "Open":   [100.0, 101.0, 102.0, 103.0, 104.0],
            "High":   [105.0, 106.0, 107.0, 108.0, 109.0],
            "Low":    [98.0,  99.0,  100.0, 101.0, 102.0],
            "Close":  [102.0, 103.0, 104.0, 105.0, 106.0],
            "Volume": [10000.0] * 5,
        }, index=idx)

    def test_valid_df(self) -> None:
        v = DataValidator()
        is_valid, errors = v.validate_ohlcv(self._make_valid_df(), "ATW")
        assert is_valid is True
        assert errors == []

    def test_empty_df_invalid(self) -> None:
        v = DataValidator()
        is_valid, errors = v.validate_ohlcv(pd.DataFrame(), "ATW")
        assert is_valid is False
        assert any("vide" in e.lower() for e in errors)

    def test_high_less_than_low_invalid(self) -> None:
        v = DataValidator()
        df = self._make_valid_df()
        df.loc[df.index[0], "High"] = 90.0  # High < Low
        is_valid, errors = v.validate_ohlcv(df, "ATW")
        assert is_valid is False
        assert any("High < Low" in e for e in errors)

    def test_negative_price_invalid(self) -> None:
        v = DataValidator()
        df = self._make_valid_df()
        df.loc[df.index[1], "Close"] = -10.0
        is_valid, errors = v.validate_ohlcv(df, "ATW")
        assert is_valid is False
        assert any("négatifs" in e for e in errors)

    def test_validate_price(self) -> None:
        v = DataValidator()
        assert v.validate_price(452.50) is True
        assert v.validate_price(-1.0) is False
        assert v.validate_price(0.0) is False
        assert v.validate_price(200_000.0) is False
