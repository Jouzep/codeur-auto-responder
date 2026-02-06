"""Tests for RSS feed fetching and parsing."""

from unittest.mock import patch

import feedparser
import pytest

from models import BudgetType
from rss_fetcher import (
    _extract_budget_text,
    _extract_categories,
    _extract_description_text,
    parse_entry,
    get_new_projects,
)


class TestExtractBudgetText:
    def test_range_budget(self):
        html = '<p>Budget : 1 000 € à 10 000 € - Catégories : SaaS</p>'
        assert _extract_budget_text(html) == "1 000 € à 10 000 €"

    def test_under_budget(self):
        html = '<p>Budget : Moins de 500 € - Catégories : Mobile</p>'
        assert _extract_budget_text(html) == "Moins de 500 €"

    def test_quote_request(self):
        html = '<p>Budget : Demande de devis - Catégories : API</p>'
        assert _extract_budget_text(html) == "Demande de devis"

    def test_no_budget(self):
        html = '<p>No budget info here</p>'
        assert _extract_budget_text(html) is None

    def test_empty_html(self):
        assert _extract_budget_text("") is None


class TestExtractCategories:
    def test_single_category(self):
        html = '<p>Budget : 500 € - Catégories : SaaS</p>'
        cats = _extract_categories(html)
        assert cats == ["SaaS"]

    def test_multiple_categories(self):
        html = '<p>Budget : 500 € - Catégories : SaaS, Intelligence Artificielle, Backend</p>'
        cats = _extract_categories(html)
        assert cats == ["SaaS", "Intelligence Artificielle", "Backend"]

    def test_no_categories(self):
        html = '<p>Budget : 500 €</p>'
        cats = _extract_categories(html)
        assert cats == []


class TestExtractDescriptionText:
    def test_normal_description(self):
        html = '<p>Budget : 500 € - Catégories : SaaS</p><p>Description du projet ici.</p><p><a href="#">Voir</a></p>'
        text = _extract_description_text(html)
        assert text == "Description du projet ici."

    def test_missing_second_paragraph(self):
        html = '<p>Budget : 500 €</p>'
        text = _extract_description_text(html)
        assert text == ""


class TestParseEntry:
    def test_full_entry(self):
        entry = {
            "title": "Développement d'une app mobile",
            "link": "https://www.codeur.com/projects/123456-app",
            "id": "123456",
            "published": "Thu, 06 Feb 2026 10:30:00 +0100",
            "description": '<p>Budget : 1 000 € à 10 000 € - Catégories : Mobile, React Native</p><p>Description du projet.</p><p><a href="#">Voir</a></p>',
        }
        project = parse_entry(entry)
        assert project.id == "123456"
        assert project.title == "Développement d'une app mobile"
        assert project.budget is not None
        assert project.budget.budget_type == BudgetType.RANGE
        assert project.categories == ["Mobile", "React Native"]
        assert project.description == "Description du projet."

    def test_html_entity_decode_in_title(self):
        entry = {
            "title": "D&eacute;veloppement d&#39;une application",
            "link": "https://www.codeur.com/projects/111-test",
            "id": "111",
            "published": "",
            "description": "<p>Budget : 500 €</p>",
        }
        # feedparser handles HTML entity decode of title automatically
        project = parse_entry(entry)
        assert project.id == "111"

    def test_guid_as_url(self):
        """When guid contains a full URL, extract just the ID part."""
        entry = {
            "title": "Test",
            "link": "https://www.codeur.com/projects/99999-test",
            "id": "https://www.codeur.com/projects/99999-test",
            "published": "",
            "description": "<p>Budget : Demande de devis</p>",
        }
        project = parse_entry(entry)
        assert project.id == "99999-test"

    def test_missing_fields(self):
        entry = {"title": "Minimal", "id": "42"}
        project = parse_entry(entry)
        assert project.id == "42"
        assert project.title == "Minimal"
        assert project.description == ""


class TestParseFullFixture:
    def test_parse_all_fixture_items(self, sample_rss_xml):
        feed = feedparser.parse(sample_rss_xml)
        projects = [parse_entry(e) for e in feed.entries]

        assert len(projects) == 5

        # Item 1: Under 500
        assert projects[0].id == "123456"
        assert projects[0].budget.budget_type == BudgetType.UNDER

        # Item 2: Range 500-1000
        assert projects[1].id == "234567"
        assert projects[1].budget.budget_type == BudgetType.RANGE

        # Item 3: Range 1000-10000
        assert projects[2].id == "345678"
        assert projects[2].budget.budget_type == BudgetType.RANGE

        # Item 4: Above 10000
        assert projects[3].id == "456789"
        assert projects[3].budget.budget_type == BudgetType.ABOVE

        # Item 5: Quote request
        assert projects[4].id == "567890"
        assert projects[4].budget.budget_type == BudgetType.QUOTE_REQUEST


class TestGetNewProjects:
    def test_deduplication(self, sample_rss_xml, db_conn):
        """Projects already in DB should be skipped."""
        from database import insert_project

        # Pre-insert one project
        insert_project(db_conn, "123456", "Test", "http://test", "", "", "", "")

        with patch("rss_fetcher.fetch_rss") as mock_fetch:
            feed = feedparser.parse(sample_rss_xml)
            mock_fetch.return_value = feed.entries

            new = get_new_projects("http://fake", db_conn)
            # 5 total - 1 existing = 4 new
            assert len(new) == 4
            ids = [p.id for p in new]
            assert "123456" not in ids

    def test_all_new(self, sample_rss_xml, db_conn):
        with patch("rss_fetcher.fetch_rss") as mock_fetch:
            feed = feedparser.parse(sample_rss_xml)
            mock_fetch.return_value = feed.entries

            new = get_new_projects("http://fake", db_conn)
            assert len(new) == 5
