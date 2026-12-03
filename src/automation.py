"""Automation workflow engine triggered upon lead submission."""

from __future__ import annotations

import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Any

import requests

from src.config import Settings
from src.database import Database
from src.llm_service import GeminiService, LeadEnrichment


@dataclass(frozen=True)
class AutomationResult:
    """Outcome summary returned to the UI after running lead automation."""

    lead_id: int
    enrichment: LeadEnrichment
    steps: list[dict[str, str]]


def send_email_smtp(
    settings: Settings,
    to_email: str,
    subject: str,
    body: str,
) -> None:
    """Send a plain-text email via SMTP_SSL (465) or STARTTLS (587) with SSL fallback."""
    msg = EmailMessage()
    msg["From"] = settings.smtp_user
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    password = (
        settings.smtp_password.replace(" ", "")
        if "gmail.com" in settings.smtp_host.lower()
        else settings.smtp_password
    )
    ssl_context = ssl.create_default_context()

    def _send_via_ssl(port: int) -> None:
        with smtplib.SMTP_SSL(settings.smtp_host, port, timeout=15, context=ssl_context) as server:
            server.login(settings.smtp_user, password)
            server.send_message(msg)

    if settings.smtp_port == 465:
        _send_via_ssl(465)
        return

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            server.ehlo()
            server.starttls(context=ssl_context)
            server.ehlo()
            server.login(settings.smtp_user, password)
            server.send_message(msg)
    except (smtplib.SMTPServerDisconnected, OSError):
        # Some networks/antivirus tools drop STARTTLS on 587; retry over implicit SSL (465).
        _send_via_ssl(465)


def trigger_webhook(webhook_url: str, payload: dict[str, Any]) -> None:
    """Post lead event JSON to an optional webhook endpoint."""
    response = requests.post(webhook_url, json=payload, timeout=10)
    response.raise_for_status()


def run_lead_automation_workflow(
    lead_id: int,
    name: str,
    email: str,
    phone: str,
    interest: str,
    message: str,
    settings: Settings,
    db: Database,
    llm: GeminiService,
) -> AutomationResult:
    """
    Execute the end-to-end automated pipeline for a captured lead:
    1. AI Lead Enrichment (classification, priority scoring, summary, draft reply)
    2. Automated Confirmation Email to the Lead (via SMTP if configured)
    3. Automated Alert Email to Admin (via SMTP if configured)
    4. Optional Webhook Notification (Slack / Zapier / Make)
    """
    workflow_name = "Lead Capture -> AI Enrichment -> Notifications"
    steps: list[dict[str, str]] = []

    def record_step(step_name: str, status: str, details: str) -> None:
        db.log_automation(lead_id, workflow_name, step_name, status, details)
        steps.append({"step": step_name, "status": status, "details": details})

    # Step 1: AI Enrichment & DB update
    enrichment = llm.enrich_lead(name=name, interest=interest, message=message)
    db.update_lead_ai_enrichment(
        lead_id=lead_id,
        ai_category=enrichment.category,
        ai_priority=enrichment.priority,
        ai_summary=enrichment.summary,
        ai_draft_reply=enrichment.draft_reply,
    )
    enrichment_mode = "Gemini AI" if llm.is_configured else "Rule-based fallback (API key missing)"
    record_step(
        "AI Lead Enrichment",
        "SUCCESS",
        f"[{enrichment_mode}] Category={enrichment.category}, Priority={enrichment.priority}",
    )

    # Step 2: Confirmation Email to User
    if settings.is_smtp_configured:
        try:
            send_email_smtp(
                settings=settings,
                to_email=email,
                subject=f"Thanks for contacting Codenixia AI — {interest}",
                body=enrichment.draft_reply,
            )
            record_step("User Confirmation Email", "SUCCESS", f"Sent confirmation to {email}")
        except Exception as exc:
            record_step("User Confirmation Email", "FAILED", f"SMTP error: {exc}")
    else:
        record_step(
            "User Confirmation Email",
            "SKIPPED",
            "SMTP credentials not configured; AI draft reply saved in Admin Dashboard.",
        )

    # Step 3: Internal Admin Alert Email
    if settings.is_smtp_configured and settings.admin_email:
        admin_body = (
            f"New {enrichment.priority}-Priority Lead (#{lead_id})\n"
            f"Name: {name}\n"
            f"Email: {email}\n"
            f"Phone: {phone or 'N/A'}\n"
            f"Interest: {interest}\n"
            f"AI Category: {enrichment.category}\n"
            f"AI Summary: {enrichment.summary}\n\n"
            f"Original Message:\n{message}\n"
        )
        try:
            send_email_smtp(
                settings=settings,
                to_email=settings.admin_email,
                subject=f"[{enrichment.priority}] New Lead: {name} ({interest})",
                body=admin_body,
            )
            record_step(
                "Admin Alert Email",
                "SUCCESS",
                f"Sent alert to {settings.admin_email}",
            )
        except Exception as exc:
            record_step("Admin Alert Email", "FAILED", f"SMTP error: {exc}")
    else:
        record_step(
            "Admin Alert Email",
            "SKIPPED",
            "Configure SMTP_* and ADMIN_EMAIL to receive real-time admin alerts.",
        )

    # Step 4: Optional Webhook Integration
    if settings.webhook_url:
        payload = {
            "event": "lead_created",
            "lead_id": lead_id,
            "name": name,
            "email": email,
            "interest": interest,
            "ai_category": enrichment.category,
            "ai_priority": enrichment.priority,
            "ai_summary": enrichment.summary,
            "text": (
                f"New {enrichment.priority} Lead #{lead_id}: {name} ({email}) — "
                f"{interest}. Summary: {enrichment.summary}"
            ),
        }
        try:
            trigger_webhook(settings.webhook_url, payload)
            record_step("Webhook Notification", "SUCCESS", "Delivered JSON payload to webhook.")
        except Exception as exc:
            record_step("Webhook Notification", "FAILED", f"Webhook error: {exc}")

    return AutomationResult(lead_id=lead_id, enrichment=enrichment, steps=steps)
