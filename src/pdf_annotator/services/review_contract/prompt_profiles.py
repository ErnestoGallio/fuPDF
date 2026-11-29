"""Profiles available in the review dialog."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PromptProfile:
    name: str
    path: Path


DEFAULT_PROMPT_PROFILE = "schoolbook"
TEXTUAL_PROMPT_PROFILE = "textual"
PROMPT_PROFILES = {
    DEFAULT_PROMPT_PROFILE: PromptProfile("Revisione multimodale (scolastica)", Path(__file__).with_name("prompt.txt")),
    TEXTUAL_PROMPT_PROFILE: PromptProfile("Revisione testuale", Path(__file__).with_name("textual_prompt.txt")),
}
