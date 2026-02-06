"""Integration tests for the full auto-responder pipeline."""

from unittest.mock import patch, MagicMock

import pytest

from config import Config
from database import init_db, insert_project, project_exists
from main import check_for_projects, process_project
from models import Budget, BudgetType, Project, ProjectStatus


class TestFullPipeline:
    @pytest.fixture
    def config(self):
        return Config(
            codeur_session_cookie="session=test",
            discord_webhook_url="https://discord.com/api/webhooks/test/test",
            discord_user_id="",
            openai_api_key="sk-test",
            min_budget=200,
            accept_under_500=True,
            accept_quote_request=True,
            check_interval_seconds=60,
        )

    @pytest.fixture
    def conn(self):
        conn = init_db(":memory:")
        yield conn
        conn.close()

    def test_full_pipeline_processes_new_projects(self, config, conn):
        """Full pipeline: RSS → filter → AI → Discord."""
        project = Project(
            id="99999",
            title="Test SaaS Project",
            link="https://www.codeur.com/projects/99999",
            pub_date="Thu, 06 Feb 2026 10:00:00 +0100",
            description="Build a SaaS platform",
            budget=Budget(BudgetType.RANGE, "1 000 € à 10 000 €", 1000, 10000),
            categories=["SaaS", "Backend"],
        )

        with patch("main.get_new_projects", return_value=[project]):
            with patch("main.fetch_project_details", return_value=project):
                with patch("main.generate_ai_paragraph", return_value="AI response text."):
                    with patch("main.send_discord_notification", return_value=True) as mock_discord:
                        check_for_projects(config, conn)

                        assert mock_discord.called
                        assert project_exists(conn, "99999")

    def test_dedup_skip(self, config, conn):
        """Already-processed projects should be skipped."""
        insert_project(conn, "11111", "Old", "http://old", "", "", "", "")

        with patch("main.get_new_projects", return_value=[]):
            with patch("main.send_discord_notification") as mock_discord:
                check_for_projects(config, conn)
                mock_discord.assert_not_called()

    def test_error_resilience(self, config, conn):
        """Pipeline should continue processing after individual project errors."""
        project1 = Project(
            id="aaaa", title="P1", link="http://p1", pub_date="", description="D1",
            budget=Budget(BudgetType.RANGE, "1 000 € à 10 000 €", 1000, 10000),
        )
        project2 = Project(
            id="bbbb", title="P2", link="http://p2", pub_date="", description="D2",
            budget=Budget(BudgetType.RANGE, "500 € à 1 000 €", 500, 1000),
        )

        with patch("main.get_new_projects", return_value=[project1, project2]):
            with patch("main.fetch_project_details", side_effect=Exception("Network error")):
                with patch("main.generate_ai_paragraph", return_value="AI text."):
                    with patch("main.send_discord_notification", return_value=True):
                        check_for_projects(config, conn)

                        assert project_exists(conn, "aaaa")
                        assert project_exists(conn, "bbbb")

    def test_filtered_project_not_notified(self, config, conn):
        """Projects filtered by budget should not trigger Discord notification."""
        config_strict = Config(
            codeur_session_cookie="", discord_webhook_url="https://webhook.test",
            discord_user_id="", openai_api_key="sk-test", min_budget=500,
            accept_under_500=False, accept_quote_request=False, check_interval_seconds=60,
        )
        project = Project(
            id="filtered1", title="Cheap", link="http://cheap", pub_date="", description="D",
            budget=Budget(BudgetType.UNDER, "Moins de 200 €", max_value=200),
        )

        with patch("main.send_discord_notification") as mock_discord:
            process_project(project, config_strict, conn)
            mock_discord.assert_not_called()
