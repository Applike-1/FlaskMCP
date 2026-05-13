"""FlaskMCP configuration management."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


class LLMConfig(BaseModel):
    """LLM provider configuration."""

    provider: str = "openai"
    model: str = "gpt-4o"
    api_key: str = ""
    base_url: str = ""
    temperature: float = 0.7
    max_tokens: int = 4096
    streaming: bool = True


class ServerConfig(BaseModel):
    """MCP server configuration."""

    name: str = "FlaskMCP"
    host: str = "0.0.0.0"
    port: int = 5000
    debug: bool = False
    transport: str = "sse"  # "sse" | "streamable-http" | "stdio"
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])
    secret_key: str = "flask-mcp-secret"
    json_response: bool = True
    stateless: bool = True


class ExternalMCPServer(BaseModel):
    """Configuration for connecting to an external MCP server."""

    name: str
    url: str = ""
    transport: str = "sse"  # "sse" | "streamable-http" | "stdio"
    command: str = ""  # for stdio transport
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True


class AgentConfig(BaseModel):
    """Agent configuration."""

    enabled: bool = True
    default_llm: str = "openai"
    system_prompt: str = "You are a helpful AI assistant with access to various tools."
    max_iterations: int = 10
    memory_enabled: bool = True
    memory_type: str = "buffer"  # "buffer" | "summary" | "redis"
    memory_max_tokens: int = 2000


class WebUIConfig(BaseModel):
    """Web management UI configuration."""

    enabled: bool = True
    admin_username: str = "admin"
    admin_password: str = "admin"
    theme: str = "dark"


class PluginConfig(BaseModel):
    """Plugin configuration."""

    enabled: bool = True
    plugin_dirs: list[str] = Field(default_factory=lambda: ["plugins"])
    auto_load: bool = True


class MCPConfig(BaseSettings):
    """Main configuration for the FlaskMCP framework."""

    server: ServerConfig = Field(default_factory=ServerConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    external_servers: list[ExternalMCPServer] = Field(default_factory=list)
    agent: AgentConfig = Field(default_factory=AgentConfig)
    web_ui: WebUIConfig = Field(default_factory=WebUIConfig)
    plugins: PluginConfig = Field(default_factory=PluginConfig)

    model_config = {"env_prefix": "FLASKMCP_", "env_nested_delimiter": "__"}

    @classmethod
    def from_yaml(cls, path: str | Path) -> "MCPConfig":
        """Load configuration from a YAML file."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return cls(**data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MCPConfig":
        """Load configuration from a dictionary."""
        return cls(**data)

    @classmethod
    def load(cls, config_path: Optional[str | Path] = None) -> "MCPConfig":
        """
        Load config with priority: explicit path > env var > default file > defaults.
        """
        if config_path:
            return cls.from_yaml(config_path)

        env_path = os.environ.get("FLASKMCP_CONFIG")
        if env_path:
            return cls.from_yaml(env_path)

        default_path = Path("config.yaml")
        if default_path.exists():
            return cls.from_yaml(default_path)

        return cls()

    def to_yaml(self, path: str | Path) -> None:
        """Save configuration to a YAML file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(self.model_dump(), f, default_flow_style=False, allow_unicode=True)
