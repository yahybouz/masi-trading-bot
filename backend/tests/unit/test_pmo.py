"""
Tests unitaires — Module PMO (BudgetManager + StreamManager)
MASI Trading Bot

Coverage cible: > 80%
"""

import pytest
from datetime import date
from unittest.mock import patch, MagicMock

from backend.app.pmo.budget_manager import BudgetManager, BudgetAllocation, Expense
from backend.app.pmo.stream_manager import StreamManager, Stream, StreamStatus
from backend.app.pmo.config import BUDGET_CONFIG


# ===========================================================================
# Fixtures
# ===========================================================================

@pytest.fixture
def budget_manager():
    """BudgetManager avec config par défaut."""
    return BudgetManager()


@pytest.fixture
def stream_manager():
    """StreamManager vierge."""
    return StreamManager()


@pytest.fixture
def bm_with_expenses(budget_manager):
    """BudgetManager avec quelques dépenses pré-enregistrées."""
    budget_manager.record_expense("infrastructure", 500, "Serveur VPS")
    budget_manager.record_expense("external_apis", 200, "API MarketData")
    return budget_manager


@pytest.fixture
def sm_with_streams(stream_manager):
    """StreamManager avec streams pré-créés."""
    stream_manager.create_stream(
        "data-ingestion", 2000, ["data-engineer"], "Stream données", milestones_total=4
    )
    stream_manager.create_stream(
        "ml-models", 3000, ["ml-engineer"], "Stream ML", milestones_total=6
    )
    return stream_manager


# ===========================================================================
# BudgetManager — Initialisation
# ===========================================================================

class TestBudgetManagerInit:

    def test_init_default_config(self, budget_manager):
        bm = budget_manager
        assert bm.total_monthly_mad == BUDGET_CONFIG["total_monthly_mad"]
        assert "infrastructure" in bm.allocations
        assert "external_apis" in bm.allocations
        assert "reserve" in bm.allocations

    def test_allocations_sum_to_total(self, budget_manager):
        total = sum(a.allocated_mad for a in budget_manager.allocations.values())
        assert abs(total - budget_manager.total_monthly_mad) < 0.01

    def test_custom_config(self):
        config = {
            "total_monthly_mad": 5000,
            "allocations": {"infra": 0.5, "api": 0.5},
            "alert_threshold": 0.9,
            "negotiation_enabled": False,
        }
        bm = BudgetManager(config=config)
        assert bm.total_monthly_mad == 5000
        assert "infra" in bm.allocations
        assert bm.alert_threshold == 0.9
        assert not bm.negotiation_enabled

    def test_month_start_is_first_of_month(self, budget_manager):
        assert budget_manager.month_start.day == 1


# ===========================================================================
# BudgetManager — record_expense
# ===========================================================================

class TestRecordExpense:

    def test_record_valid_expense(self, budget_manager):
        expense = budget_manager.record_expense("infrastructure", 100, "Test")
        assert isinstance(expense, Expense)
        assert expense.amount == 100
        assert expense.category == "infrastructure"

    def test_expense_updates_spent(self, budget_manager):
        budget_manager.record_expense("infrastructure", 300, "EC2")
        assert budget_manager.allocations["infrastructure"].spent_mad == 300

    def test_multiple_expenses_accumulate(self, budget_manager):
        budget_manager.record_expense("external_apis", 100, "API1")
        budget_manager.record_expense("external_apis", 150, "API2")
        assert budget_manager.allocations["external_apis"].spent_mad == 250

    def test_invalid_category_raises(self, budget_manager):
        with pytest.raises(ValueError, match="Catégorie inconnue"):
            budget_manager.record_expense("unknown_cat", 100, "test")

    def test_negative_amount_raises(self, budget_manager):
        with pytest.raises(ValueError, match="positif"):
            budget_manager.record_expense("infrastructure", -50, "test")

    def test_zero_amount_raises(self, budget_manager):
        with pytest.raises(ValueError):
            budget_manager.record_expense("infrastructure", 0, "test")

    def test_expense_stored_in_history(self, budget_manager):
        budget_manager.record_expense("reserve", 200, "Emergency fund")
        assert len(budget_manager.allocations["reserve"].expenses) == 1
        assert budget_manager.allocations["reserve"].expenses[0].description == "Emergency fund"


# ===========================================================================
# BudgetManager — BudgetAllocation properties
# ===========================================================================

class TestBudgetAllocationProperties:

    def test_remaining_mad(self):
        alloc = BudgetAllocation(category="infra", allocated_mad=1000, spent_mad=300)
        assert alloc.remaining_mad == 700

    def test_consumption_rate(self):
        alloc = BudgetAllocation(category="infra", allocated_mad=1000, spent_mad=500)
        assert alloc.consumption_rate == 0.5

    def test_consumption_rate_zero_allocated(self):
        alloc = BudgetAllocation(category="infra", allocated_mad=0)
        assert alloc.consumption_rate == 0.0

    def test_alert_threshold_triggered(self):
        alloc = BudgetAllocation(category="infra", allocated_mad=1000, spent_mad=850)
        assert alloc.is_over_alert_threshold is True

    def test_alert_threshold_not_triggered(self):
        alloc = BudgetAllocation(category="infra", allocated_mad=1000, spent_mad=700)
        assert alloc.is_over_alert_threshold is False


# ===========================================================================
# BudgetManager — get_burn_rate
# ===========================================================================

class TestGetBurnRate:

    def test_burn_rate_returns_dict(self, bm_with_expenses):
        rate = bm_with_expenses.get_burn_rate()
        assert isinstance(rate, dict)
        assert "total" in rate

    def test_burn_rate_includes_all_categories(self, budget_manager):
        rate = budget_manager.get_burn_rate()
        for cat in budget_manager.allocations:
            assert cat in rate

    def test_burn_rate_no_expenses_is_zero(self, budget_manager):
        rate = budget_manager.get_burn_rate()
        assert rate["total"] == 0.0

    def test_burn_rate_positive_after_expense(self, bm_with_expenses):
        rate = bm_with_expenses.get_burn_rate()
        assert rate["infrastructure"] > 0


# ===========================================================================
# BudgetManager — forecast_end_of_month
# ===========================================================================

class TestForecastEndOfMonth:

    def test_forecast_returns_dict(self, bm_with_expenses):
        forecast = bm_with_expenses.forecast_end_of_month()
        assert isinstance(forecast, dict)
        assert "total" in forecast

    def test_forecast_includes_categories(self, bm_with_expenses):
        forecast = bm_with_expenses.forecast_end_of_month()
        for cat in bm_with_expenses.allocations:
            assert cat in forecast

    def test_forecast_fields_present(self, bm_with_expenses):
        forecast = bm_with_expenses.forecast_end_of_month()
        total = forecast["total"]
        assert "current_spend" in total
        assert "projected_total" in total
        assert "allocated" in total
        assert "days_remaining" in total

    def test_forecast_days_remaining_positive(self, budget_manager):
        forecast = budget_manager.forecast_end_of_month()
        assert forecast["total"]["days_remaining"] >= 0


# ===========================================================================
# BudgetManager — negotiate_allocation
# ===========================================================================

class TestNegotiateAllocation:

    def test_successful_transfer(self, budget_manager):
        result = budget_manager.negotiate_allocation("reserve", "infrastructure", 100)
        assert "reserve" in result
        assert "infrastructure" in result

    def test_transfer_reduces_source(self, budget_manager):
        initial = budget_manager.allocations["reserve"].allocated_mad
        budget_manager.negotiate_allocation("reserve", "infrastructure", 200)
        assert budget_manager.allocations["reserve"].allocated_mad == initial - 200

    def test_transfer_increases_dest(self, budget_manager):
        initial = budget_manager.allocations["infrastructure"].allocated_mad
        budget_manager.negotiate_allocation("reserve", "infrastructure", 200)
        assert budget_manager.allocations["infrastructure"].allocated_mad == initial + 200

    def test_invalid_source_raises(self, budget_manager):
        with pytest.raises(ValueError, match="source"):
            budget_manager.negotiate_allocation("nonexistent", "infrastructure", 100)

    def test_invalid_dest_raises(self, budget_manager):
        with pytest.raises(ValueError, match="destination"):
            budget_manager.negotiate_allocation("reserve", "nonexistent", 100)

    def test_insufficient_balance_raises(self, budget_manager):
        reserve_alloc = budget_manager.allocations["reserve"].allocated_mad
        with pytest.raises(ValueError, match="insuffisant"):
            budget_manager.negotiate_allocation("reserve", "infrastructure", reserve_alloc + 1)

    def test_negotiation_disabled_raises(self):
        config = {**BUDGET_CONFIG, "negotiation_enabled": False}
        bm = BudgetManager(config=config)
        with pytest.raises(PermissionError):
            bm.negotiate_allocation("reserve", "infrastructure", 100)

    def test_negative_transfer_raises(self, budget_manager):
        with pytest.raises(ValueError, match="positif"):
            budget_manager.negotiate_allocation("reserve", "infrastructure", -100)


# ===========================================================================
# BudgetManager — get_summary
# ===========================================================================

class TestGetSummary:

    def test_summary_structure(self, budget_manager):
        summary = budget_manager.get_summary()
        assert "total_monthly_mad" in summary
        assert "total_spent_mad" in summary
        assert "total_remaining_mad" in summary
        assert "categories" in summary
        assert "burn_rate" in summary

    def test_summary_totals_consistent(self, bm_with_expenses):
        summary = bm_with_expenses.get_summary()
        assert (
            abs(summary["total_spent_mad"] + summary["total_remaining_mad"]
                - summary["total_monthly_mad"]) < 0.01
        )

    def test_summary_month_format(self, budget_manager):
        summary = budget_manager.get_summary()
        assert len(summary["month"]) == 7  # YYYY-MM


# ===========================================================================
# BudgetManager — send_weekly_report
# ===========================================================================

class TestSendWeeklyReport:

    def test_returns_false_without_telegram_config(self, budget_manager):
        with patch.dict("os.environ", {}, clear=True):
            result = budget_manager.send_weekly_report()
        assert result is False

    @patch("backend.app.pmo.budget_manager.httpx.post")
    def test_returns_true_on_success(self, mock_post, budget_manager):
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        with patch.dict("os.environ", {
            "TELEGRAM_BOT_TOKEN": "fake_token",
            "TELEGRAM_CHAT_ID": "123456",
        }):
            result = budget_manager.send_weekly_report()

        assert result is True
        mock_post.assert_called_once()

    @patch("backend.app.pmo.budget_manager.httpx.post", side_effect=Exception("Network error"))
    def test_returns_false_on_error(self, mock_post, budget_manager):
        with patch.dict("os.environ", {
            "TELEGRAM_BOT_TOKEN": "fake_token",
            "TELEGRAM_CHAT_ID": "123456",
        }):
            result = budget_manager.send_weekly_report()
        assert result is False


# ===========================================================================
# StreamManager — create_stream
# ===========================================================================

class TestCreateStream:

    def test_create_stream_basic(self, stream_manager):
        s = stream_manager.create_stream("test-stream", 1000)
        assert s.name == "test-stream"
        assert s.budget_mad == 1000

    def test_create_stream_with_agents(self, stream_manager):
        s = stream_manager.create_stream("s1", 500, agents=["dev", "qa"])
        assert "dev" in s.agents
        assert "qa" in s.agents

    def test_create_duplicate_stream_raises(self, stream_manager):
        stream_manager.create_stream("dup", 100)
        with pytest.raises(ValueError, match="existe déjà"):
            stream_manager.create_stream("dup", 200)

    def test_negative_budget_raises(self, stream_manager):
        with pytest.raises(ValueError, match="négatif"):
            stream_manager.create_stream("s1", -100)

    def test_stream_stored_in_streams(self, stream_manager):
        stream_manager.create_stream("stored", 100)
        assert "stored" in stream_manager.streams

    def test_stream_default_status_planned(self, stream_manager):
        s = stream_manager.create_stream("new", 100)
        assert s.status == StreamStatus.PLANNED

    def test_stream_with_milestones(self, stream_manager):
        s = stream_manager.create_stream("ms-stream", 1000, milestones_total=5)
        assert s.milestones_total == 5
        assert s.milestones_done == 0


# ===========================================================================
# StreamManager — get_stream_status
# ===========================================================================

class TestGetStreamStatus:

    def test_get_existing_stream_status(self, sm_with_streams):
        status = sm_with_streams.get_stream_status("data-ingestion")
        assert status["name"] == "data-ingestion"

    def test_get_unknown_stream_raises(self, stream_manager):
        with pytest.raises(KeyError):
            stream_manager.get_stream_status("nonexistent")

    def test_status_dict_has_expected_keys(self, sm_with_streams):
        result = sm_with_streams.get_stream_status("ml-models")
        for key in ["name", "status", "budget_mad", "spent_mad", "agents"]:
            assert key in result


# ===========================================================================
# StreamManager — allocate_agent
# ===========================================================================

class TestAllocateAgent:

    def test_allocate_agent_success(self, sm_with_streams):
        assignment = sm_with_streams.allocate_agent("qa-engineer", "data-ingestion")
        assert assignment.agent_role == "qa-engineer"
        assert assignment.active is True

    def test_allocate_to_unknown_stream_raises(self, stream_manager):
        with pytest.raises(KeyError):
            stream_manager.allocate_agent("dev", "nonexistent")

    def test_allocate_duplicate_active_agent_raises(self, sm_with_streams):
        with pytest.raises(ValueError, match="déjà assigné"):
            sm_with_streams.allocate_agent("data-engineer", "data-ingestion")

    def test_deallocate_allows_reassign(self, sm_with_streams):
        sm_with_streams.deallocate_agent("data-engineer", "data-ingestion")
        assignment = sm_with_streams.allocate_agent("data-engineer", "data-ingestion")
        assert assignment.active is True

    def test_agent_appears_in_active_agents(self, sm_with_streams):
        sm_with_streams.allocate_agent("devops", "ml-models")
        status = sm_with_streams.get_stream_status("ml-models")
        assert "devops" in status["active_agents"]


# ===========================================================================
# StreamManager — get_kpis
# ===========================================================================

class TestGetKpis:

    def test_kpis_structure(self, sm_with_streams):
        kpis = sm_with_streams.get_kpis()
        assert "summary" in kpis
        assert "streams" in kpis
        assert "generated_at" in kpis

    def test_kpis_total_streams_count(self, sm_with_streams):
        kpis = sm_with_streams.get_kpis()
        assert kpis["summary"]["total_streams"] == 2

    def test_kpis_total_budget(self, sm_with_streams):
        kpis = sm_with_streams.get_kpis()
        # data-ingestion: 2000 + ml-models: 3000
        assert kpis["summary"]["total_budget_mad"] == 5000

    def test_kpis_empty_manager(self, stream_manager):
        kpis = stream_manager.get_kpis()
        assert kpis["summary"]["total_streams"] == 0
        assert kpis["summary"]["total_budget_mad"] == 0

    def test_kpis_milestone_rate(self, sm_with_streams):
        sm_with_streams.complete_milestone("data-ingestion")
        kpis = sm_with_streams.get_kpis()
        # 1 done out of 10 total
        assert kpis["summary"]["milestones_completed"] == 1

    def test_list_streams_returns_all(self, sm_with_streams):
        streams = sm_with_streams.list_streams()
        assert len(streams) == 2


# ===========================================================================
# Stream — properties
# ===========================================================================

class TestStreamProperties:

    def test_remaining_budget(self):
        s = Stream(name="s", budget_mad=1000, spent_mad=400)
        assert s.remaining_budget_mad == 600

    def test_budget_consumption_rate(self):
        s = Stream(name="s", budget_mad=1000, spent_mad=250)
        assert s.budget_consumption_rate == 0.25

    def test_budget_consumption_rate_zero_budget(self):
        s = Stream(name="s", budget_mad=0)
        assert s.budget_consumption_rate == 0.0

    def test_milestone_completion_rate(self):
        s = Stream(name="s", budget_mad=0, milestones_total=4, milestones_done=3)
        assert s.milestone_completion_rate == 0.75

    def test_milestone_rate_no_milestones(self):
        s = Stream(name="s", budget_mad=0)
        assert s.milestone_completion_rate == 0.0

    def test_to_dict_keys(self):
        s = Stream(name="s", budget_mad=1000)
        d = s.to_dict()
        for key in ["name", "status", "budget_mad", "agents", "milestones_total"]:
            assert key in d
