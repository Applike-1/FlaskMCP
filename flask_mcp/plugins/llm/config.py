"""
LLM Plugin configuration.

Engine-agnostic LLM capability — any large language model can plug in
via the abstract LLMEngine interface.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    """Top-level LLM plugin configuration."""

    default_engine: str = ""
    """Default engine ID when multiple engines are registered."""

    max_tokens: int = 4096
    """Default max output tokens."""

    temperature: float = 0.7
    """Default temperature."""

    timeout: int = 120
    """Request timeout in seconds."""

    history_limit: int = 50
    """Max conversation history entries to keep."""
