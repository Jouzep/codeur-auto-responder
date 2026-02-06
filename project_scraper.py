"""Scrape full project details from Codeur.com project pages.

Uses session cookies for authenticated access to get the complete
project description beyond what's available in the RSS feed.
"""

import logging
import random
import time

import httpx
from bs4 import BeautifulSoup

from models import Project

logger = logging.getLogger(__name__)

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}


class CookieExpiredError(Exception):
    """Raised when session cookies are no longer valid."""


def _build_cookies(session_cookie: str) -> dict[str, str]:
    """Parse cookie string into a dict. Handles both key=value pairs and raw values."""
    cookies = {}
    for part in session_cookie.split(";"):
        part = part.strip()
        if "=" in part:
            key, value = part.split("=", 1)
            cookies[key.strip()] = value.strip()
        elif part:
            cookies["_codeur_session"] = part
    return cookies


def extract_csrf_token(html_content: str) -> str | None:
    """Extract the CSRF authenticity token from a Codeur.com page."""
    soup = BeautifulSoup(html_content, "html.parser")
    meta = soup.find("meta", attrs={"name": "csrf-token"})
    if meta and meta.get("content"):
        return meta["content"]
    # Fallback: look for hidden input
    inp = soup.find("input", attrs={"name": "authenticity_token"})
    if inp and inp.get("value"):
        return inp["value"]
    return None


def fetch_project_details(project: Project, session_cookie: str) -> Project:
    """Fetch the full project page and extract the complete description.

    Adds a random delay (5-30s) before fetching to simulate human behavior.
    Raises CookieExpiredError if the session is no longer valid.
    """
    # Random delay to avoid detection
    delay = random.uniform(5, 30)
    logger.info("Waiting %.1fs before fetching project %s", delay, project.id)
    time.sleep(delay)

    cookies = _build_cookies(session_cookie)

    try:
        resp = httpx.get(
            project.link,
            headers=BROWSER_HEADERS,
            cookies=cookies,
            follow_redirects=True,
            timeout=15,
        )
    except httpx.HTTPError as e:
        logger.error("HTTP error fetching project %s: %s", project.id, e)
        raise

    # Check for authentication failures
    if resp.status_code in (401, 403):
        raise CookieExpiredError(f"HTTP {resp.status_code}: session cookies expired")

    # Check for login redirect
    final_url = str(resp.url)
    if "/login" in final_url or "/connexion" in final_url or "/sign_in" in final_url:
        raise CookieExpiredError(f"Redirected to login page: {final_url}")

    resp.raise_for_status()

    # Parse the full project description
    soup = BeautifulSoup(resp.text, "html.parser")

    # Try common selectors for project description on Codeur.com
    description_el = (
        soup.find("div", class_="project-description")
        or soup.find("div", class_="description")
        or soup.find("div", {"id": "project-description"})
        or soup.find("article")
    )

    if description_el:
        project.description_full = description_el.get_text(separator="\n", strip=True)
        logger.info("Fetched full description for project %s (%d chars)",
                     project.id, len(project.description_full))
    else:
        logger.warning("Could not find description element for project %s", project.id)
        project.description_full = project.description

    return project
