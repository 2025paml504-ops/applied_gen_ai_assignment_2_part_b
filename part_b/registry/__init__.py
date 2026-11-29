"""Public API for the versioned TechDocs prompt registry."""

from .base import PromptSpec, VersionedRegistry
from .prompts import PROMPT_REGISTRY

__all__ = ["PromptSpec", "VersionedRegistry", "PROMPT_REGISTRY"]
