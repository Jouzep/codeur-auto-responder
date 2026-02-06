"""SQLite database for project deduplication and status tracking."""

import sqlite3
from typing import Optional

from models import ProjectStatus


def init_db(db_path: str = "codeur_projects.db") -> sqlite3.Connection:
    """Create the projects table if it doesn't exist and return connection."""
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            link TEXT NOT NULL,
            pub_date TEXT,
            budget_raw TEXT,
            categories TEXT,
            description TEXT,
            ai_response TEXT,
            status TEXT NOT NULL DEFAULT 'new',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    conn.commit()
    return conn


def project_exists(conn: sqlite3.Connection, project_id: str) -> bool:
    """Check if a project has already been processed."""
    cursor = conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,))
    return cursor.fetchone() is not None


def insert_project(
    conn: sqlite3.Connection,
    project_id: str,
    title: str,
    link: str,
    pub_date: str,
    budget_raw: str,
    categories: str,
    description: str,
    status: ProjectStatus = ProjectStatus.NEW,
) -> None:
    """Insert a new project into the database."""
    conn.execute(
        """
        INSERT OR IGNORE INTO projects (id, title, link, pub_date, budget_raw, categories, description, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (project_id, title, link, pub_date, budget_raw, categories, description, status.value),
    )
    conn.commit()


def update_status(
    conn: sqlite3.Connection,
    project_id: str,
    status: ProjectStatus,
    ai_response: Optional[str] = None,
) -> None:
    """Update a project's status and optionally store the AI response."""
    if ai_response is not None:
        conn.execute(
            "UPDATE projects SET status = ?, ai_response = ?, updated_at = datetime('now') WHERE id = ?",
            (status.value, ai_response, project_id),
        )
    else:
        conn.execute(
            "UPDATE projects SET status = ?, updated_at = datetime('now') WHERE id = ?",
            (status.value, project_id),
        )
    conn.commit()
