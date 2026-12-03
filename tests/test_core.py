"""Unit and integration tests for core application modules."""

from __future__ import annotations

import smtplib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from src.automation import run_lead_automation_workflow, send_email_smtp
from src.config import Settings
from src.database import Database
from src.knowledge_base import load_knowledge_base, retrieve_relevant_context
from src.llm_service import GeminiService, LeadEnrichment
from src.validators import validate_lead_form


def _make_test_settings(db_path: Path, smtp_user: str = "") -> Settings:
    return Settings(
        gemini_api_key="",
        gemini_model="gemini-3.5-flash-lite",
        admin_password="secret",
        sqlite_db_path=db_path,
        smtp_host="smtp.gmail.com",
        smtp_port=587,
        smtp_user=smtp_user,
        smtp_password="test-app-password" if smtp_user else "",
        admin_email="admin@example.com" if smtp_user else "",
        webhook_url="",
    )


class CoreModuleTests(unittest.TestCase):
    def test_lead_form_validation(self) -> None:
        errors = validate_lead_form("A", "bad-email", "abc", "", "short")
        self.assertEqual(len(errors), 5)

        ok_errors = validate_lead_form(
            "Priya Verma",
            "priya@example.com",
            "+91 9876543210",
            "AI & LLM Engineering Bootcamp",
            "I want to join the upcoming weekend cohort.",
        )
        self.assertEqual(ok_errors, [])

    def test_knowledge_retrieval(self) -> None:
        entries = load_knowledge_base()
        context, topics = retrieve_relevant_context("What is the fee for the AI LLM program?", entries)
        self.assertIn("AI & LLM Engineering Program", topics)
        self.assertIn("24,999", context)

    def test_configuration_flags(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test.db"
            unconfigured = _make_test_settings(db_path)
            self.assertFalse(unconfigured.is_smtp_configured)
            self.assertFalse(GeminiService(unconfigured).is_configured)

            placeholder_settings = Settings(
                gemini_api_key="your_gemini_api_key_here",
                gemini_model="gemini-2.5-flash",
                admin_password="secret",
                sqlite_db_path=db_path,
                smtp_host="smtp.gmail.com",
                smtp_port=587,
                smtp_user="user@example.com",
                smtp_password="test-app-password",
                admin_email="admin@example.com",
                webhook_url="",
            )
            self.assertTrue(placeholder_settings.is_smtp_configured)
            self.assertFalse(GeminiService(placeholder_settings).is_configured)

    def test_database_and_automation_workflow(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test.db"
            settings = _make_test_settings(db_path)
            db = Database(db_path)
            llm = GeminiService(settings)

            lead_id = db.create_lead(
                name="Rohan Mehta",
                email="rohan@example.com",
                phone="9876543210",
                interest="Corporate AI & Automation Consulting",
                message="Need a custom lead qualification chatbot for our sales team.",
            )
            self.assertEqual(lead_id, 1)

            mock_enrichment = LeadEnrichment(
                category="Corporate Consulting",
                priority="High",
                summary="Sales team seeking a custom lead qualification chatbot.",
                draft_reply="Hi Rohan, thanks for reaching out about custom AI chatbots!",
            )

            with patch.object(llm, "enrich_lead", return_value=mock_enrichment):
                result = run_lead_automation_workflow(
                    lead_id=lead_id,
                    name="Rohan Mehta",
                    email="rohan@example.com",
                    phone="9876543210",
                    interest="Corporate AI & Automation Consulting",
                    message="Need a custom lead qualification chatbot for our sales team.",
                    settings=settings,
                    db=db,
                    llm=llm,
                )

            self.assertEqual(result.enrichment.priority, "High")
            leads = db.list_leads()
            self.assertEqual(leads[0]["ai_category"], "Corporate Consulting")
            self.assertEqual(leads[0]["ai_priority"], "High")

            logs = db.list_automation_logs()
            self.assertEqual(len(logs), 3)  # AI Enrichment + User Email (skipped) + Admin Email (skipped)
            self.assertEqual(db.get_metrics()["high_priority_leads"], 1)

    def test_smtp_ssl_fallback_on_disconnect(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            settings = _make_test_settings(Path(tmp_dir) / "test.db", smtp_user="user@gmail.com")
            ssl_server = MagicMock()
            with (
                patch("src.automation.smtplib.SMTP", side_effect=smtplib.SMTPServerDisconnected("Connection unexpectedly closed")),
                patch("src.automation.smtplib.SMTP_SSL") as mock_ssl,
            ):
                mock_ssl.return_value.__enter__.return_value = ssl_server
                send_email_smtp(settings, "lead@example.com", "Subject", "Body")

            mock_ssl.assert_called_once()
            ssl_server.login.assert_called_once_with("user@gmail.com", "test-app-password")
            ssl_server.send_message.assert_called_once()


if __name__ == "__main__":
    unittest.main()
