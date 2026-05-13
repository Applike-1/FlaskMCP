"""
API Hub Plugin configuration.

The API Hub is the integration bus that connects all capabilities
(TTS, Dify, Digital Human, custom) and allows building pipelines
that chain them together.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class PipelineStepConfig(BaseModel):
    """A single step in a pipeline."""
    connector: str = ""
    """Connector (tool) name to call, e.g. 'tts_generate_audio', 'dify_chat'."""

    params: dict = Field(default_factory=dict)
    """Static params merged into the call. Dynamic params come from previous step output."""

    output_map: dict = Field(default_factory=dict)
    """Map previous step output keys → this step input keys.
    E.g. {"answer": "text"} means take prev.answer as this.text."""


class PipelineConfig(BaseModel):
    """A named pipeline definition."""
    id: str = ""
    name: str = ""
    description: str = ""
    steps: list[PipelineStepConfig] = Field(default_factory=list)


class ApiHubConfig(BaseModel):
    """Top-level API Hub configuration."""

    max_pipeline_steps: int = 10
    """Safety limit on pipeline step count."""

    timeout_per_step: int = 120
    """Timeout per pipeline step in seconds."""

    builtin_pipelines: bool = True
    """Whether to register built-in example pipelines on startup."""
