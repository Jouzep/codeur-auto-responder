"""Discord webhook notification sender for project alerts and errors."""

import logging
import time
from typing import Optional

import httpx

from models import GeneratedResponse, Project

logger = logging.getLogger(__name__)

# Embed colors
COLOR_SUCCESS = 0x2ECC71  # Green
COLOR_NEW_PROJECT = 0x3498DB  # Blue
COLOR_ERROR = 0xE74C3C  # Red


def _truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def build_project_embed(
    project: Project,
    response: Optional[GeneratedResponse] = None,
    user_id: str = "",
) -> dict:
    """Build a Discord embed for a new project notification.

    When a response is generated, the full message is included
    for easy copy-paste into Codeur.com.
    If user_id is provided, the user will be pinged.
    """
    budget_text = project.budget.raw_text if project.budget else "Non spécifié"
    categories_text = ", ".join(project.categories) if project.categories else "Non spécifiées"

    fields = [
        {"name": "💰 Budget", "value": budget_text, "inline": True},
        {"name": "🏷️ Catégories", "value": categories_text, "inline": True},
        {"name": "📅 Publié le", "value": project.pub_date or "N/A", "inline": True},
    ]

    if project.description:
        fields.append({
            "name": "📝 Description",
            "value": _truncate(project.description, 300),
            "inline": False,
        })

    if response:
        # Show the full response (Discord field limit is 1024 chars)
        fields.append({
            "name": "✉️ Message à poster",
            "value": _truncate(response.full_response, 1024),
            "inline": False,
        })
        color = COLOR_SUCCESS
        footer_text = "✅ Réponse prête — copier-coller sur Codeur.com"
    else:
        color = COLOR_NEW_PROJECT
        footer_text = "🔍 Nouveau projet détecté"

    payload = {
        "embeds": [
            {
                "title": f"📋 {_truncate(project.title, 200)}",
                "url": project.link,
                "color": color,
                "fields": fields,
                "footer": {"text": footer_text},
            }
        ]
    }

    if user_id:
        payload["content"] = f"<@{user_id}>"

    return payload


def build_error_embed(error_type: str, message: str, user_id: str = "") -> dict:
    """Build a Discord embed for error notifications (e.g., cookie expiry)."""
    payload = {
        "embeds": [
            {
                "title": f"🚨 {error_type}",
                "description": message,
                "color": COLOR_ERROR,
            }
        ]
    }

    if user_id:
        payload["content"] = f"<@{user_id}>"

    return payload


def send_discord_notification(
    webhook_url: str,
    payload: dict,
    max_retries: int = 3,
) -> bool:
    """Send a Discord webhook notification with retry on rate-limit (429).

    Returns True if sent successfully, False otherwise.
    """
    for attempt in range(max_retries):
        try:
            resp = httpx.post(webhook_url, json=payload, timeout=10)

            if resp.status_code == 204:
                logger.info("Discord notification sent successfully")
                return True

            if resp.status_code == 429:
                retry_after = resp.json().get("retry_after", 5)
                logger.warning("Discord rate-limited, retrying after %ss", retry_after)
                time.sleep(retry_after)
                continue

            logger.error("Discord webhook failed: %d %s", resp.status_code, resp.text)
            return False

        except httpx.HTTPError as e:
            logger.error("Discord webhook error (attempt %d): %s", attempt + 1, e)
            if attempt < max_retries - 1:
                time.sleep(2)

    return False
