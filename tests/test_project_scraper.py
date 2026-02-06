"""Tests for project page scraping and cookie handling."""

from unittest.mock import patch, MagicMock

import httpx
import pytest

from models import Project
from project_scraper import (
    CookieExpiredError,
    _build_cookies,
    extract_csrf_token,
    fetch_project_details,
)


class TestBuildCookies:
    def test_key_value_pairs(self):
        cookies = _build_cookies("_session=abc123; user_id=42")
        assert cookies == {"_session": "abc123", "user_id": "42"}

    def test_raw_value(self):
        cookies = _build_cookies("raw_session_value_here")
        assert cookies == {"_codeur_session": "raw_session_value_here"}


class TestExtractCsrfToken:
    def test_meta_tag(self):
        html = '<html><head><meta name="csrf-token" content="abc123token"></head></html>'
        assert extract_csrf_token(html) == "abc123token"

    def test_hidden_input(self):
        html = '<form><input type="hidden" name="authenticity_token" value="xyz789"></form>'
        assert extract_csrf_token(html) == "xyz789"

    def test_meta_preferred_over_input(self):
        html = '<html><head><meta name="csrf-token" content="meta_token"></head><body><form><input type="hidden" name="authenticity_token" value="input_token"></form></body></html>'
        assert extract_csrf_token(html) == "meta_token"

    def test_no_token_returns_none(self):
        html = '<html><body>No token here</body></html>'
        assert extract_csrf_token(html) is None


class TestFetchProjectDetails:
    @pytest.fixture
    def project(self):
        return Project(
            id="12345",
            title="Test Project",
            link="https://www.codeur.com/projects/12345-test",
            pub_date="",
            description="Short description",
        )

    def test_successful_fetch(self, project):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.url = "https://www.codeur.com/projects/12345-test"
        mock_response.text = '<html><body><div class="project-description">Full description here with details.</div></body></html>'

        with patch("project_scraper.httpx.get", return_value=mock_response):
            with patch("project_scraper.time.sleep"):
                result = fetch_project_details(project, "session=abc")
                assert result.description_full == "Full description here with details."

    def test_401_raises_cookie_expired(self, project):
        mock_response = MagicMock()
        mock_response.status_code = 401

        with patch("project_scraper.httpx.get", return_value=mock_response):
            with patch("project_scraper.time.sleep"):
                with pytest.raises(CookieExpiredError):
                    fetch_project_details(project, "session=abc")

    def test_403_raises_cookie_expired(self, project):
        mock_response = MagicMock()
        mock_response.status_code = 403

        with patch("project_scraper.httpx.get", return_value=mock_response):
            with patch("project_scraper.time.sleep"):
                with pytest.raises(CookieExpiredError):
                    fetch_project_details(project, "session=abc")

    def test_login_redirect_raises_cookie_expired(self, project):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.url = "https://www.codeur.com/login"
        mock_response.text = "<html>Login page</html>"

        with patch("project_scraper.httpx.get", return_value=mock_response):
            with patch("project_scraper.time.sleep"):
                with pytest.raises(CookieExpiredError):
                    fetch_project_details(project, "session=abc")

    def test_connexion_redirect_raises_cookie_expired(self, project):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.url = "https://www.codeur.com/connexion"

        with patch("project_scraper.httpx.get", return_value=mock_response):
            with patch("project_scraper.time.sleep"):
                with pytest.raises(CookieExpiredError):
                    fetch_project_details(project, "session=abc")

    def test_missing_description_element_falls_back(self, project):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.url = "https://www.codeur.com/projects/12345-test"
        mock_response.text = '<html><body><p>No matching selector</p></body></html>'

        with patch("project_scraper.httpx.get", return_value=mock_response):
            with patch("project_scraper.time.sleep"):
                result = fetch_project_details(project, "session=abc")
                assert result.description_full == project.description

    def test_link_format_preserved(self, project):
        """Verify the project link is used as-is for the GET request."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.url = project.link
        mock_response.text = '<html><body><div class="project-description">Content</div></body></html>'

        with patch("project_scraper.httpx.get", return_value=mock_response) as mock_get:
            with patch("project_scraper.time.sleep"):
                fetch_project_details(project, "session=abc")
                call_args = mock_get.call_args
                assert call_args[0][0] == project.link
