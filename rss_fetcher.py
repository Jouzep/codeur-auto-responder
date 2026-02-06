"""RSS feed fetcher and parser for Codeur.com projects.

Parses the RSS feed at https://www.codeur.com/projects?format=rss
and extracts project data including budget and categories from the
HTML description field.
"""

import html
import logging
import re
import sqlite3
from typing import Optional

import feedparser
from bs4 import BeautifulSoup

from budget_filter import parse_budget
from database import project_exists
from models import Budget, Project

logger = logging.getLogger(__name__)


def _extract_budget_text(description_html: str) -> Optional[str]:
    """Extract the budget text from the RSS description HTML.

    The description format is:
      <p>Budget : {BUDGET} - Catégories : {CAT1}, {CAT2}</p>
      <p>{description}...</p>
      <p><a href="...">Voir ce projet sur Codeur</a></p>
    """
    soup = BeautifulSoup(description_html, "html.parser")
    first_p = soup.find("p")
    if not first_p:
        return None

    text = first_p.get_text()
    # Extract budget portion: "Budget : X" up to " - Catégories" or end
    match = re.search(r"Budget\s*:\s*(.+?)(?:\s*-\s*Cat[eé]gories|$)", text)
    if match:
        return match.group(1).strip()
    return None


def _extract_categories(description_html: str) -> list[str]:
    """Extract category list from the RSS description HTML."""
    soup = BeautifulSoup(description_html, "html.parser")
    first_p = soup.find("p")
    if not first_p:
        return []

    text = first_p.get_text()
    match = re.search(r"Cat[eé]gories\s*:\s*(.+)", text)
    if match:
        cats = match.group(1).strip()
        return [c.strip() for c in cats.split(",") if c.strip()]
    return []


def _extract_description_text(description_html: str) -> str:
    """Extract the project description text (second paragraph) from RSS HTML."""
    soup = BeautifulSoup(description_html, "html.parser")
    paragraphs = soup.find_all("p")
    if len(paragraphs) >= 2:
        return paragraphs[1].get_text().strip()
    return ""


def parse_entry(entry: dict) -> Project:
    """Parse a single feedparser entry into a Project model."""
    # feedparser auto-decodes HTML entities in title
    title = entry.get("title", "").strip()

    # Description comes as CDATA HTML — decode any remaining entities
    raw_description = entry.get("description", "") or entry.get("summary", "")
    description_html = html.unescape(raw_description)

    # Extract structured data from description HTML
    budget_text = _extract_budget_text(description_html)
    budget = parse_budget(budget_text) if budget_text else None
    categories = _extract_categories(description_html)
    description_text = _extract_description_text(description_html)

    # guid is the numeric project ID
    guid = entry.get("id", "") or entry.get("guid", "")
    # Strip URL prefix if guid is a full URL, keep just the ID
    if "/" in guid:
        guid = guid.rstrip("/").split("/")[-1]

    return Project(
        id=guid,
        title=title,
        link=entry.get("link", ""),
        pub_date=entry.get("published", ""),
        description=description_text,
        budget=budget,
        categories=categories,
    )


def fetch_rss(url: str) -> list[dict]:
    """Fetch and parse the RSS feed, returning raw feedparser entries."""
    feed = feedparser.parse(url)
    if feed.bozo and not feed.entries:
        logger.error("RSS feed parse error: %s", feed.bozo_exception)
        return []
    return feed.entries


def get_new_projects(url: str, conn: sqlite3.Connection) -> list[Project]:
    """Fetch RSS feed and return only projects not already in the database."""
    entries = fetch_rss(url)
    new_projects = []

    for entry in entries:
        project = parse_entry(entry)
        if not project.id:
            logger.warning("Skipping entry with no ID: %s", project.title)
            continue
        if project_exists(conn, project.id):
            continue
        new_projects.append(project)

    logger.info("Found %d new projects out of %d RSS entries", len(new_projects), len(entries))
    return new_projects
