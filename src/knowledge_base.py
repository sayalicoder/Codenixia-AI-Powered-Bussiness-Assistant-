"""Lightweight knowledge base loader and keyword-scored retrieval."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from src.config import BASE_DIR

DEFAULT_KB_PATH = BASE_DIR / "data" / "knowledge_base.json"


@dataclass(frozen=True)
class KnowledgeEntry:
    """Single structured knowledge document."""

    id: str
    topic: str
    keywords: list[str]
    content: str


def load_knowledge_base(kb_path: Path = DEFAULT_KB_PATH) -> list[KnowledgeEntry]:
    """Load structured business/course entries from JSON."""
    with kb_path.open("r", encoding="utf-8") as f:
        raw_items = json.load(f)

    return [
        KnowledgeEntry(
            id=item["id"],
            topic=item["topic"],
            keywords=item.get("keywords", []),
            content=item["content"],
        )
        for item in raw_items
    ]


def _tokenize(text: str) -> set[str]:
    """Extract lowercase alphanumeric tokens."""
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def retrieve_relevant_context(
    query: str,
    entries: list[KnowledgeEntry],
    top_k: int = 3,
) -> tuple[str, list[str]]:
    """
    Score knowledge entries against the user query and return formatted context
    along with matched topic names.
    """
    if not entries:
        return "", []

    query_tokens = _tokenize(query)
    scored: list[tuple[int, KnowledgeEntry]] = []

    for entry in entries:
        keyword_tokens = _tokenize(" ".join(entry.keywords))
        topic_tokens = _tokenize(entry.topic)
        content_tokens = _tokenize(entry.content)

        # Weight explicit keywords and topic titles higher than body words.
        score = (
            len(query_tokens & keyword_tokens) * 3
            + len(query_tokens & topic_tokens) * 2
            + len(query_tokens & content_tokens)
        )
        scored.append((score, entry))

    scored.sort(key=lambda pair: pair[0], reverse=True)

    # Always include at least the top matches, and ensure overview is included when scores are tied at 0.
    selected = [entry for score, entry in scored[:top_k] if score > 0]
    if not selected:
        selected = entries[: min(top_k, len(entries))]

    context_blocks = [f"### {entry.topic}\n{entry.content}" for entry in selected]
    matched_topics = [entry.topic for entry in selected]
    return "\n\n".join(context_blocks), matched_topics
