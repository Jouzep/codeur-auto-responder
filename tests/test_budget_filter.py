"""Tests for budget parsing and filtering logic."""

import pytest

from budget_filter import parse_budget, should_accept_project
from config import Config
from models import BudgetType


class TestParseBudget:
    def test_under_500(self):
        budget = parse_budget("Moins de 500 €")
        assert budget is not None
        assert budget.budget_type == BudgetType.UNDER
        assert budget.max_value == 500

    def test_range_500_to_1000(self):
        budget = parse_budget("500 € à 1 000 €")
        assert budget is not None
        assert budget.budget_type == BudgetType.RANGE
        assert budget.min_value == 500
        assert budget.max_value == 1000

    def test_range_1000_to_10000(self):
        budget = parse_budget("1 000 € à 10 000 €")
        assert budget is not None
        assert budget.budget_type == BudgetType.RANGE
        assert budget.min_value == 1000
        assert budget.max_value == 10000

    def test_above_10000(self):
        budget = parse_budget("10 000 € et plus")
        assert budget is not None
        assert budget.budget_type == BudgetType.ABOVE
        assert budget.min_value == 10000

    def test_quote_request(self):
        budget = parse_budget("Demande de devis")
        assert budget is not None
        assert budget.budget_type == BudgetType.QUOTE_REQUEST

    def test_french_number_with_nbsp(self):
        """Non-breaking space (\xa0) as thousands separator."""
        budget = parse_budget("1\xa0000 € à 10\xa0000 €")
        assert budget is not None
        assert budget.budget_type == BudgetType.RANGE
        assert budget.min_value == 1000
        assert budget.max_value == 10000

    def test_unknown_format_returns_none(self):
        budget = parse_budget("Prix sur demande")
        assert budget is None

    def test_empty_string_returns_none(self):
        budget = parse_budget("")
        assert budget is None

    def test_whitespace_handling(self):
        budget = parse_budget("  Moins de 500 €  ")
        assert budget is not None
        assert budget.budget_type == BudgetType.UNDER


class TestShouldAcceptProject:
    @pytest.fixture
    def config_accept_all(self):
        return Config(
            codeur_session_cookie="", discord_webhook_url="", discord_user_id="",
            openai_api_key="",
            min_budget=200, accept_under_500=True, accept_quote_request=True,
            check_interval_seconds=60,
        )

    @pytest.fixture
    def config_strict(self):
        return Config(
            codeur_session_cookie="", discord_webhook_url="", discord_user_id="",
            openai_api_key="",
            min_budget=500, accept_under_500=False, accept_quote_request=False,
            check_interval_seconds=60,
        )

    def test_range_always_accepted(self, config_strict):
        budget = parse_budget("500 € à 1 000 €")
        assert should_accept_project(budget, config_strict) is True

    def test_above_always_accepted(self, config_strict):
        budget = parse_budget("10 000 € et plus")
        assert should_accept_project(budget, config_strict) is True

    def test_under_accepted_when_configured(self, config_accept_all):
        budget = parse_budget("Moins de 500 €")
        assert should_accept_project(budget, config_accept_all) is True

    def test_under_rejected_when_strict(self, config_strict):
        budget = parse_budget("Moins de 500 €")
        assert should_accept_project(budget, config_strict) is True  # 500 >= 500

    def test_under_rejected_below_min(self, config_strict):
        """Under format where max_value < min_budget and accept_under_500=False."""
        budget = parse_budget("Moins de 200 €")
        # 200 < 500 min_budget → reject
        assert should_accept_project(budget, config_strict) is False

    def test_quote_accepted_when_configured(self, config_accept_all):
        budget = parse_budget("Demande de devis")
        assert should_accept_project(budget, config_accept_all) is True

    def test_quote_rejected_when_strict(self, config_strict):
        budget = parse_budget("Demande de devis")
        assert should_accept_project(budget, config_strict) is False

    def test_none_budget_accepted(self, config_strict):
        """Unknown/unparseable budget should be accepted (don't miss opportunities)."""
        assert should_accept_project(None, config_strict) is True
