"""Codeur.com Auto-Responder — Entry point and scheduler.

Monitors the Codeur.com RSS feed for new projects, filters by budget,
generates AI-personalized responses, and sends Discord notifications.
"""

import logging
import os
import sys
import time

import schedule

from ai_responder import assemble_full_response, generate_ai_paragraph
from budget_filter import should_accept_project
from config import Config, load_config
from database import init_db, insert_project, update_status
from discord_notifier import (
    build_error_embed,
    build_project_embed,
    send_discord_notification,
)
from models import ProjectStatus
from project_scraper import CookieExpiredError, fetch_project_details
from rss_fetcher import get_new_projects

logger = logging.getLogger(__name__)

# Global flag to prevent spamming cookie-expiry alerts
_cookies_expired = False


def setup_logging() -> None:
    """Configure logging to console and file."""
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    log_path = os.getenv("LOG_PATH", "auto_responder.log")
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(console_handler)
    root.addHandler(file_handler)


def process_project(project, config: Config, conn) -> None:
    """Process a single project through the pipeline."""
    global _cookies_expired

    # 1. Insert into DB
    insert_project(
        conn,
        project_id=project.id,
        title=project.title,
        link=project.link,
        pub_date=project.pub_date,
        budget_raw=project.budget.raw_text if project.budget else "",
        categories=", ".join(project.categories),
        description=project.description,
    )

    # 2. Budget filter
    if not should_accept_project(project.budget, config):
        logger.info("Project %s filtered out by budget: %s", project.id, project.budget)
        update_status(conn, project.id, ProjectStatus.FILTERED_OUT)
        return

    # 3. Scrape full project details (if cookies available)
    if config.codeur_session_cookie and not _cookies_expired:
        try:
            project = fetch_project_details(project, config.codeur_session_cookie)
        except CookieExpiredError:
            _cookies_expired = True
            logger.error("Session cookies expired!")
            if config.discord_webhook_url:
                send_discord_notification(
                    config.discord_webhook_url,
                    build_error_embed(
                        "Cookies Expirés",
                        "Les cookies de session Codeur.com ont expiré. "
                        "Veuillez les renouveler dans le fichier .env et redémarrer le script.",
                        user_id=config.discord_user_id,
                    ),
                )
        except Exception as e:
            logger.error("Failed to scrape project %s: %s", project.id, e)

    # 4. Generate AI response
    response = None
    if config.openai_api_key:
        try:
            ai_paragraph = generate_ai_paragraph(project, config.openai_api_key)
            response = assemble_full_response(project.id, ai_paragraph)
            update_status(conn, project.id, ProjectStatus.AI_GENERATED, response.full_response)
            logger.info("AI response generated for project %s", project.id)
        except Exception as e:
            logger.error("AI generation failed for project %s: %s", project.id, e)

    # 5. Discord notification
    if config.discord_webhook_url:
        payload = build_project_embed(project, response, user_id=config.discord_user_id)
        send_discord_notification(config.discord_webhook_url, payload)
        update_status(conn, project.id, ProjectStatus.NOTIFIED)


def check_for_projects(config: Config, conn) -> None:
    """Main job: fetch RSS, filter, and process new projects."""
    try:
        new_projects = get_new_projects(config.rss_url, conn)
        if not new_projects:
            logger.debug("No new projects found")
            return

        logger.info("Processing %d new projects", len(new_projects))
        for project in new_projects:
            try:
                process_project(project, config, conn)
            except Exception as e:
                logger.error("Error processing project %s: %s", project.id, e)

    except Exception as e:
        logger.error("Error in check cycle: %s", e)


def main() -> None:
    """Entry point: initialize and start the scheduler loop."""
    setup_logging()
    logger.info("=== Codeur.com Auto-Responder starting ===")

    config = load_config()
    conn = init_db(config.db_path)

    logger.info("Config: min_budget=%d, interval=%ds",
                config.min_budget, config.check_interval_seconds)

    # Run once immediately
    check_for_projects(config, conn)

    # Schedule recurring checks
    schedule.every(config.check_interval_seconds).seconds.do(
        check_for_projects, config=config, conn=conn
    )

    logger.info("Scheduler started (every %ds). Press Ctrl+C to stop.", config.check_interval_seconds)

    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
