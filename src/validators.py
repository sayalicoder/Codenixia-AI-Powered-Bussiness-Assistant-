"""Input validation helpers for lead capture and user inputs."""

from __future__ import annotations

import re

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")


def validate_lead_form(
    name: str,
    email: str,
    phone: str,
    interest: str,
    message: str,
) -> list[str]:
    """Validate lead form fields and return a list of human-readable error messages."""
    errors: list[str] = []

    if not name or len(name.strip()) < 2:
        errors.append("Please enter your full name (at least 2 characters).")

    if not email or not EMAIL_REGEX.match(email.strip()):
        errors.append("Please enter a valid email address.")

    if phone and phone.strip() and not PHONE_REGEX.match(phone.strip()):
        errors.append("Phone number should be 7-20 digits (with optional +, -, spaces).")

    if not interest or not interest.strip():
        errors.append("Please select an area of interest.")

    if not message or len(message.strip()) < 10:
        errors.append("Please provide a brief inquiry or requirement (at least 10 characters).")

    return errors
