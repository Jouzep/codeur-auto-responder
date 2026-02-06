"""Shared test fixtures for the Codeur.com auto-responder."""

import sqlite3
from pathlib import Path

import pytest

from config import Config
from database import init_db
from models import Budget, BudgetType, GeneratedResponse, Project


FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"


@pytest.fixture
def sample_rss_xml() -> str:
    """Load the sample RSS XML fixture."""
    return (FIXTURES_DIR / "sample_rss.xml").read_text(encoding="utf-8")


@pytest.fixture
def db_conn() -> sqlite3.Connection:
    """Create an in-memory SQLite database with the schema initialized."""
    conn = init_db(":memory:")
    yield conn
    conn.close()


@pytest.fixture
def sample_project() -> Project:
    """A sample project for testing."""
    return Project(
        id="345678",
        title="Développement plateforme SaaS avec IA",
        link="https://www.codeur.com/projects/345678-plateforme-saas",
        pub_date="Wed, 05 Feb 2026 16:45:00 +0100",
        description="Nous cherchons un développeur fullstack pour construire une plateforme SaaS intégrant des fonctionnalités d'IA générative.",
        budget=Budget(
            budget_type=BudgetType.RANGE,
            raw_text="1 000 € à 10 000 €",
            min_value=1000,
            max_value=10000,
        ),
        categories=["SaaS", "Intelligence Artificielle", "Backend"],
    )


@pytest.fixture
def sample_generated_response() -> GeneratedResponse:
    """A sample generated response for testing."""
    return GeneratedResponse(
        project_id="345678",
        ai_paragraph="Test AI paragraph for testing purposes.",
        full_response="Bonjour,\n\nTest AI paragraph for testing purposes.\n\nFreelancer Name",
    )


@pytest.fixture
def mock_config() -> Config:
    """A test configuration with safe defaults."""
    return Config(
        codeur_session_cookie="test_session_cookie_value",
        discord_webhook_url="https://discord.com/api/webhooks/test/test",
        discord_user_id="",
        openai_api_key="sk-test-key",
        min_budget=200,
        accept_under_500=True,
        accept_quote_request=True,
        check_interval_seconds=60,
    )
