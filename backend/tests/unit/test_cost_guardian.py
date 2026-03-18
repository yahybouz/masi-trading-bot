"""
Tests unitaires pour le Cost Guardian.
Coverage target: >80%
"""

import pytest
from unittest.mock import AsyncMock, patch
from app.cost_guardian.guardian import CostGuardian


@pytest.fixture
def guardian():
    """Instance fraîche du Cost Guardian pour chaque test."""
    return CostGuardian()


class TestCostGuardian:
    """Tests du Cost Guardian."""

    @pytest.mark.asyncio
    async def test_is_allowed_initially(self, guardian):
        """Un provider est autorisé par défaut."""
        assert await guardian.is_allowed("openai") is True

    @pytest.mark.asyncio
    async def test_record_call_increments_counters(self, guardian):
        """Un appel enregistré incrémente les compteurs."""
        await guardian.record_call("openai", cost=0.01)
        stats = guardian.get_stats()
        assert stats["daily_costs"]["openai"] == 0.01
        assert stats["daily_calls"]["openai"] == 1

    @pytest.mark.asyncio
    async def test_provider_killed_when_daily_limit_exceeded(self, guardian):
        """Provider bloqué si coût journalier dépasse le seuil stop."""
        with patch.object(guardian, "_send_telegram_alert", new_callable=AsyncMock):
            # Dépasser le seuil stop
            await guardian.record_call("openai", cost=15.00)
            assert await guardian.is_allowed("openai") is False

    @pytest.mark.asyncio
    async def test_warn_sent_at_warn_threshold(self, guardian):
        """Avertissement envoyé quand coût dépasse le seuil warn."""
        with patch.object(guardian, "_send_telegram_alert", new_callable=AsyncMock) as mock_alert:
            await guardian.record_call("openai", cost=6.00)
            mock_alert.assert_called_once()
            assert "WARN" in mock_alert.call_args[0][0]

    @pytest.mark.asyncio
    async def test_multiple_providers_tracked_independently(self, guardian):
        """Chaque provider est suivi indépendamment."""
        await guardian.record_call("openai", cost=2.00)
        await guardian.record_call("yahoo", cost=1.00)
        stats = guardian.get_stats()
        assert stats["daily_costs"]["openai"] == 2.00
        assert stats["daily_costs"]["yahoo"] == 1.00

    @pytest.mark.asyncio
    async def test_get_stats_returns_limits(self, guardian):
        """get_stats() retourne les limites configurées."""
        stats = guardian.get_stats()
        assert "limits" in stats
        assert stats["limits"]["daily_stop"] > 0

    @pytest.mark.asyncio
    async def test_killed_provider_stays_killed(self, guardian):
        """Un provider tué reste bloqué même après de nouveaux appels."""
        with patch.object(guardian, "_send_telegram_alert", new_callable=AsyncMock):
            await guardian.record_call("openai", cost=15.00)
            await guardian.record_call("openai", cost=1.00)
            assert await guardian.is_allowed("openai") is False
