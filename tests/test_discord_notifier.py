"""Tests for Discord webhook notification building and sending."""

from unittest.mock import patch, MagicMock

import pytest

from discord_notifier import (
    _truncate,
    build_error_embed,
    build_project_embed,
    send_discord_notification,
    COLOR_SUCCESS,
    COLOR_NEW_PROJECT,
    COLOR_ERROR,
)
from models import Budget, BudgetType, GeneratedResponse, Project


class TestTruncate:
    def test_short_text_unchanged(self):
        assert _truncate("hello", 10) == "hello"

    def test_exact_length_unchanged(self):
        assert _truncate("hello", 5) == "hello"

    def test_long_text_truncated(self):
        result = _truncate("hello world", 8)
        assert result == "hello..."
        assert len(result) == 8

    def test_very_short_limit(self):
        result = _truncate("hello", 4)
        assert result == "h..."


class TestBuildProjectEmbed:
    def test_basic_embed_fields(self, sample_project):
        payload = build_project_embed(sample_project)
        embed = payload["embeds"][0]

        assert "Développement plateforme SaaS" in embed["title"]
        assert embed["url"] == sample_project.link
        assert embed["color"] == COLOR_NEW_PROJECT

        field_names = [f["name"] for f in embed["fields"]]
        assert "💰 Budget" in field_names
        assert "🏷️ Catégories" in field_names
        assert "📅 Publié le" in field_names

    def test_embed_with_response(self, sample_project, sample_generated_response):
        payload = build_project_embed(sample_project, response=sample_generated_response)
        embed = payload["embeds"][0]

        field_names = [f["name"] for f in embed["fields"]]
        assert "✉️ Message à poster" in field_names
        assert embed["color"] == COLOR_SUCCESS
        assert "copier-coller" in embed["footer"]["text"]

    def test_description_truncated_to_300(self, sample_project):
        sample_project.description = "A" * 500
        payload = build_project_embed(sample_project)
        embed = payload["embeds"][0]

        desc_field = next(f for f in embed["fields"] if f["name"] == "📝 Description")
        assert len(desc_field["value"]) <= 300

    def test_response_truncated_to_1024(self, sample_project, sample_generated_response):
        sample_generated_response.full_response = "B" * 2000
        payload = build_project_embed(sample_project, response=sample_generated_response)
        embed = payload["embeds"][0]

        resp_field = next(f for f in embed["fields"] if f["name"] == "✉️ Message à poster")
        assert len(resp_field["value"]) <= 1024

    def test_no_budget_shows_non_specifie(self):
        project = Project(id="1", title="Test", link="http://test", pub_date="", description="Test")
        payload = build_project_embed(project)
        embed = payload["embeds"][0]

        budget_field = next(f for f in embed["fields"] if f["name"] == "💰 Budget")
        assert budget_field["value"] == "Non spécifié"

    def test_no_response_shows_detected_footer(self, sample_project):
        payload = build_project_embed(sample_project)
        embed = payload["embeds"][0]
        assert "Nouveau projet détecté" in embed["footer"]["text"]

    def test_user_ping_included(self, sample_project):
        payload = build_project_embed(sample_project, user_id="123456789")
        assert payload["content"] == "<@123456789>"

    def test_no_ping_without_user_id(self, sample_project):
        payload = build_project_embed(sample_project, user_id="")
        assert "content" not in payload

    def test_error_embed_ping(self):
        payload = build_error_embed("Test Error", "message", user_id="123456789")
        assert payload["content"] == "<@123456789>"


class TestBuildErrorEmbed:
    def test_error_embed_structure(self):
        payload = build_error_embed("Cookies Expirés", "Les cookies ont expiré")
        embed = payload["embeds"][0]

        assert "Cookies Expirés" in embed["title"]
        assert embed["description"] == "Les cookies ont expiré"
        assert embed["color"] == COLOR_ERROR


class TestSendDiscordNotification:
    def test_successful_send(self):
        mock_response = MagicMock()
        mock_response.status_code = 204

        with patch("discord_notifier.httpx.post", return_value=mock_response) as mock_post:
            result = send_discord_notification("https://webhook.test", {"test": True})
            assert result is True
            mock_post.assert_called_once()

    def test_rate_limit_retry(self):
        rate_limit_response = MagicMock()
        rate_limit_response.status_code = 429
        rate_limit_response.json.return_value = {"retry_after": 0.1}

        success_response = MagicMock()
        success_response.status_code = 204

        with patch("discord_notifier.httpx.post", side_effect=[rate_limit_response, success_response]):
            with patch("discord_notifier.time.sleep"):
                result = send_discord_notification("https://webhook.test", {"test": True})
                assert result is True

    def test_server_error_returns_false(self):
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"

        with patch("discord_notifier.httpx.post", return_value=mock_response):
            result = send_discord_notification("https://webhook.test", {"test": True})
            assert result is False
