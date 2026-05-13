"""
Dify Plugin configuration models.

The Dify plugin connects FlaskMCP to a Dify backend instance,
exposing Dify's Chat / Completion / Workflow capabilities as
standard MCP tools.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class DifyConfig(BaseModel):
    """Top-level Dify plugin configuration."""

    base_url: str = "http://localhost"
    """Dify server base URL (e.g. ``http://localhost``, ``https://api.dify.ai``)."""

    api_key: str = ""
    """Default Dify App API key.  Each app type can override this."""

    chat_api_key: str = ""
    """API key for the Chat app (falls back to ``api_key``)."""

    completion_api_key: str = ""
    """API key for the Completion app (falls back to ``api_key``)."""

    workflow_api_key: str = ""
    """API key for the Workflow app (falls back to ``api_key``)."""

    timeout: int = 120
    """HTTP request timeout in seconds."""

    default_user: str = "flaskmcp"
    """Default ``user`` identifier sent to Dify."""

    # --- derived helpers ---

    def get_chat_key(self) -> str:
        return self.chat_api_key or self.api_key

    def get_completion_key(self) -> str:
        return self.completion_api_key or self.api_key

    def get_workflow_key(self) -> str:
        return self.workflow_api_key or self.api_key
