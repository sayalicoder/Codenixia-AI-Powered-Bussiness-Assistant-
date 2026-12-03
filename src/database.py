"""SQLite storage layer for leads, chat logs, and automation execution logs."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def _utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


class Database:
    """Thread-safe SQLite helper for application persistence."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_schema(self) -> None:
        """Create required tables if they do not exist."""
        with self._connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    phone TEXT DEFAULT '',
                    interest TEXT NOT NULL,
                    message TEXT NOT NULL,
                    ai_category TEXT DEFAULT 'Pending',
                    ai_priority TEXT DEFAULT 'Medium',
                    ai_summary TEXT DEFAULT '',
                    ai_draft_reply TEXT DEFAULT '',
                    status TEXT DEFAULT 'New',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    user_query TEXT NOT NULL,
                    bot_response TEXT NOT NULL,
                    matched_topics TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS automation_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lead_id INTEGER,
                    workflow_name TEXT NOT NULL,
                    step_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    details TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (lead_id) REFERENCES leads(id) ON DELETE CASCADE
                );
                """
            )

    def create_lead(
        self,
        name: str,
        email: str,
        phone: str,
        interest: str,
        message: str,
    ) -> int:
        """Insert a new lead and return its row ID."""
        with self._connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO leads (name, email, phone, interest, message, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    name.strip(),
                    email.strip(),
                    phone.strip(),
                    interest.strip(),
                    message.strip(),
                    _utc_now_iso(),
                ),
            )
            return int(cursor.lastrowid)

    def update_lead_ai_enrichment(
        self,
        lead_id: int,
        ai_category: str,
        ai_priority: str,
        ai_summary: str,
        ai_draft_reply: str,
    ) -> None:
        """Store AI-generated classification, summary, and draft response for a lead."""
        with self._connection() as conn:
            conn.execute(
                """
                UPDATE leads
                SET ai_category = ?, ai_priority = ?, ai_summary = ?, ai_draft_reply = ?
                WHERE id = ?
                """,
                (ai_category, ai_priority, ai_summary, ai_draft_reply, lead_id),
            )

    def update_lead_status(self, lead_id: int, status: str) -> None:
        """Update CRM status of a lead."""
        with self._connection() as conn:
            conn.execute(
                "UPDATE leads SET status = ? WHERE id = ?",
                (status, lead_id),
            )

    def list_leads(self) -> list[dict[str, Any]]:
        """Fetch all leads ordered newest first."""
        with self._connection() as conn:
            rows = conn.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]

    def log_chat(
        self,
        session_id: str,
        user_query: str,
        bot_response: str,
        matched_topics: list[str],
    ) -> int:
        """Record a chatbot interaction."""
        with self._connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO chat_logs (session_id, user_query, bot_response, matched_topics, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    user_query.strip(),
                    bot_response.strip(),
                    ", ".join(matched_topics),
                    _utc_now_iso(),
                ),
            )
            return int(cursor.lastrowid)

    def list_chat_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        """Fetch recent chat logs."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM chat_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def log_automation(
        self,
        lead_id: int | None,
        workflow_name: str,
        step_name: str,
        status: str,
        details: str,
    ) -> int:
        """Record an automation step execution outcome."""
        with self._connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO automation_logs (lead_id, workflow_name, step_name, status, details, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (lead_id, workflow_name, step_name, status, details, _utc_now_iso()),
            )
            return int(cursor.lastrowid)

    def list_automation_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        """Fetch recent automation logs joined with lead email when available."""
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT a.*, l.name AS lead_name, l.email AS lead_email
                FROM automation_logs a
                LEFT JOIN leads l ON a.lead_id = l.id
                ORDER BY a.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def get_metrics(self) -> dict[str, int]:
        """Return aggregate dashboard counts."""
        with self._connection() as conn:
            total_leads = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
            high_priority = conn.execute(
                "SELECT COUNT(*) FROM leads WHERE ai_priority = 'High'"
            ).fetchone()[0]
            total_chats = conn.execute("SELECT COUNT(*) FROM chat_logs").fetchone()[0]
            successful_automations = conn.execute(
                "SELECT COUNT(*) FROM automation_logs WHERE status = 'SUCCESS'"
            ).fetchone()[0]
            return {
                "total_leads": int(total_leads),
                "high_priority_leads": int(high_priority),
                "total_chats": int(total_chats),
                "successful_automations": int(successful_automations),
            }
