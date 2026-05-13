"""
Digital Human Plugin configuration models.

Supports multiple backends:
  - built-in: browser-based CSS/JS animation (no GPU needed)
  - sadtalker: SadTalker API (local or remote)
  - musetalk: MuseTalk API
  - liveportrait: LivePortrait API
  - custom: user-provided engine
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class DigitalHumanConfig(BaseModel):
    """Top-level digital human plugin configuration."""

    avatar_dir: str = "static/avatars"
    """Directory to store avatar images."""

    video_dir: str = "static/videos"
    """Directory to store generated videos."""

    default_avatar: str = ""
    """Default avatar image filename (in avatar_dir)."""

    # --- Backend API (for SadTalker / MuseTalk / LivePortrait) ---

    backend_url: str = ""
    """Backend API URL for video generation (e.g. http://localhost:7860)."""

    backend_type: str = "builtin"
    """Backend type: 'builtin', 'sadtalker', 'musetalk', 'liveportrait', 'custom'."""

    timeout: int = 300
    """Backend request timeout in seconds (video gen can be slow)."""

    # --- Animation params ---

    idle_animation: bool = True
    """Enable idle blinking/breathing animation in builtin mode."""

    video_width: int = 512
    """Output video width."""

    video_height: int = 512
    """Output video height."""
