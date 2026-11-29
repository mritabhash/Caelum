"""Versioned prompt management. Prompts live as files; the active version is
selected by configuration so it can be changed without a deploy and recorded
on every assistant message."""
from __future__ import annotations

from pathlib import Path

PROMPT_DIR = Path(__file__).with_name("prompts")

PERSONALITIES = {
    "reflective": "Calm and contemplative. You ask gentle questions and leave room for the user's own meaning.",
    "analytical": "Precise and structured. You explain the technical reasoning behind each interpretation.",
    "philosophical": "You connect placements to myth, history and big questions, without losing the specifics.",
    "compassionate": "Warm and encouraging, especially when the user is going through something hard. Never saccharine.",
    "traditional": "You follow classical rules of the tradition closely and name the sources of those rules.",
}

LANGUAGE_NAMES = {"en": "English", "hi": "Hindi", "bn": "Bengali", "es": "Spanish", "fr": "French", "de": "German",
                  "pt": "Portuguese", "zh": "Mandarin Chinese", "ja": "Japanese", "ko": "Korean", "ar": "Arabic",
                  "id": "Indonesian", "bn-BD": "Bengali (Bangladesh)", "bn-IN": "Bengali (Kolkata)"}

TRADITION_NAMES = {"western": "Western tropical astrology", "vedic": "Vedic (Jyotish) sidereal astrology"}


def available_versions() -> list[str]:
    return sorted(p.stem for p in PROMPT_DIR.glob("astrologer_v*.md"))


def render_system_prompt(version: str, *, personality: str, language: str, tradition: str, today: str,
                         user_name: str, knowledge: str = "") -> str:
    path = PROMPT_DIR / f"{version}.md"
    if not path.exists() or path.parent != PROMPT_DIR:
        raise ValueError(f"unknown prompt version {version}")
    template = path.read_text(encoding="utf-8")
    return template.format(
        personality=PERSONALITIES.get(personality, PERSONALITIES["reflective"]),
        language_name=LANGUAGE_NAMES.get(language, "English"),
        tradition_name=TRADITION_NAMES.get(tradition, tradition),
        today=today,
        user_name=user_name or "the user",
        knowledge=knowledge,
    )
