"""Gemini LLM service for grounded business chat and AI lead enrichment."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import requests

from src.config import Settings

try:
    from google import genai
    from google.genai import types

    _HAS_GOOGLE_GENAI = True
except ImportError:
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]
    _HAS_GOOGLE_GENAI = False


@dataclass(frozen=True)
class LeadEnrichment:
    """Structured AI analysis of a submitted lead."""

    category: str
    priority: str
    summary: str
    draft_reply: str


SYSTEM_PROMPT = """You are the AI Business & Admissions Assistant for Codenixia AI & Automation Solutions.
Your goal is to explain everything in a detailed, well-structured, and easy-to-understand way so that anyone (whether beginner, student, or non-technical business owner) can follow effortlessly.

Response guidelines:
1. Ground every answer in the provided Business Knowledge Context without inventing facts, prices, or policies.
2. Write clearly in simple, everyday language. Whenever you mention a technical term (like LLM, RAG, API, or Workflow Automation), briefly explain what it means in plain English.
3. Structure detailed answers with clear headings and bullet points where helpful:
   - **Overview**: A clear 2-3 sentence summary answering the question directly.
   - **Key Details**: Bullet points covering curriculum/deliverables, duration, pricing, prerequisites, and support/outcomes.
   - **Who It Is Best For**: Briefly clarify who benefits most.
   - **Recommended Next Step**: Invite the user to fill out the **Lead Capture** tab if they want a free demo, syllabus walkthrough, or custom business quote.
4. If a specific detail is missing from the context, politely state what is not listed and guide them to submit the **Lead Capture** form so our team can give an exact answer."""


class GeminiService:
    """Wrapper around Gemini API supporting google-genai SDK with REST fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = (
            genai.Client(api_key=settings.gemini_api_key)
            if (_HAS_GOOGLE_GENAI and self.is_configured)
            else None
        )

    @property
    def is_configured(self) -> bool:
        """Return True when a non-placeholder Gemini API key is configured."""
        key = self.settings.gemini_api_key.strip()
        return bool(key) and key != "your_gemini_api_key_here"

    def _call_gemini(
        self,
        prompt: str,
        system_instruction: str | None = None,
        temperature: float = 0.3,
        json_mode: bool = False,
    ) -> str:
        """Call Gemini via google-genai SDK when installed, else via REST API."""
        if self.client is not None and types is not None:
            config_kwargs: dict[str, Any] = {"temperature": temperature}
            if system_instruction:
                config_kwargs["system_instruction"] = system_instruction
            if json_mode:
                config_kwargs["response_mime_type"] = "application/json"

            response = self.client.models.generate_content(
                model=self.settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(**config_kwargs),
            )
            return (response.text or "").strip()

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent"
        )
        gen_config: dict[str, Any] = {"temperature": temperature}
        if json_mode:
            gen_config["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_config,
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        resp = requests.post(
            url,
            params={"key": self.settings.gemini_api_key},
            json=payload,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            return ""
        parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(part.get("text", "") for part in parts).strip()

    def generate_chat_reply(
        self,
        user_query: str,
        context: str,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        """Generate a context-grounded assistant response."""
        if not self.is_configured:
            return (
                "Gemini API key is not configured yet. Please add `GEMINI_API_KEY` to your "
                "`.env` file (or Streamlit Secrets) to enable live AI responses."
            )

        history_lines: list[str] = []
        if history:
            for msg in history[-6:]:
                role_label = "User" if msg.get("role") == "user" else "Assistant"
                history_lines.append(f"{role_label}: {msg.get('content', '')}")
        history_block = "\n".join(history_lines) if history_lines else "None"

        prompt = (
            f"Business Knowledge Context:\n{context}\n\n"
            f"Recent Conversation:\n{history_block}\n\n"
            f"Current User Question:\n{user_query}"
        )

        try:
            text = self._call_gemini(
                prompt=prompt,
                system_instruction=SYSTEM_PROMPT,
                temperature=0.3,
                json_mode=False,
            )
            return text or (
                "I could not generate a response right now. Please try rephrasing your question."
            )
        except Exception as exc:
            return f"Unable to reach Gemini API right now ({type(exc).__name__}: {exc})."

    def enrich_lead(
        self,
        name: str,
        interest: str,
        message: str,
    ) -> LeadEnrichment:
        """Classify lead priority/category, summarize intent, and draft a welcome email."""
        fallback = LeadEnrichment(
            category=interest or "General Inquiry",
            priority="Medium",
            summary=f"{name} inquired about {interest}: {message[:120]}",
            draft_reply=(
                f"Hi {name},\n\n"
                f"Thank you for reaching out regarding {interest}. Our team has received your inquiry "
                "and will get back to you within 24 hours with next steps.\n\n"
                "Best regards,\nCodenixia AI Team"
            ),
        )

        if not self.is_configured:
            return fallback

        prompt = f"""Analyze this inbound business lead and return ONLY valid JSON with keys:
- "category": one of ["Course Enrollment", "Corporate Consulting", "Demo Request", "General Inquiry"]
- "priority": one of ["High", "Medium", "Low"] (High if urgent, ready to enroll, or corporate project inquiry)
- "summary": concise 1-sentence internal summary for the sales/admissions team
- "draft_reply": warm, personalized 3-4 sentence email reply addressed to the lead

Lead Details:
Name: {name}
Selected Interest: {interest}
Message: {message}
"""

        try:
            raw_text = self._call_gemini(
                prompt=prompt,
                temperature=0.2,
                json_mode=True,
            )
            parsed = _parse_json_object(raw_text)
            return LeadEnrichment(
                category=str(parsed.get("category") or fallback.category),
                priority=_normalize_priority(str(parsed.get("priority") or "Medium")),
                summary=str(parsed.get("summary") or fallback.summary),
                draft_reply=str(parsed.get("draft_reply") or fallback.draft_reply),
            )
        except Exception:
            return fallback


def _parse_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from LLM output."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE)
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object")
    return data


def _normalize_priority(value: str) -> str:
    """Normalize priority label to High, Medium, or Low."""
    lowered = value.strip().lower()
    if "high" in lowered:
        return "High"
    if "low" in lowered:
        return "Low"
    return "Medium"
