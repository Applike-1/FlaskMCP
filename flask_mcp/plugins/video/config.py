"""
Video Plugin configuration.

Engine-agnostic video generation — any talking-head / video model
can plug in via the abstract VideoEngine interface.
"""

from __future__ import annotations

from pydantic import BaseModel


class VideoConfig(BaseModel):
    """Top-level Video plugin configuration."""

    output_dir: str = "static/videos"
    """Directory to store generated videos."""

    default_engine: str = ""
    """Default engine ID when multiple engines are registered."""

    timeout: int = 600
    """Request timeout in seconds (video generation can be slow)."""

    max_duration: int = 300
    """Maximum video duration in seconds."""
