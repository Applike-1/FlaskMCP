"""Tests for configuration management."""

import tempfile
from pathlib import Path

from flask_mcp.core.config import MCPConfig, LLMConfig, ServerConfig


class TestMCPConfig:

    def test_default_config(self):
        config = MCPConfig()
        assert config.server.name == "FlaskMCP"
        assert config.server.port == 5000
        assert config.llm.provider == "openai"
        assert config.agent.enabled is True

    def test_yaml_roundtrip(self):
        config = MCPConfig(
            server=ServerConfig(name="TestApp", port=8080),
            llm=LLMConfig(provider="anthropic", model="claude-3"),
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test_config.yaml"
            config.to_yaml(path)

            loaded = MCPConfig.from_yaml(path)
            assert loaded.server.name == "TestApp"
            assert loaded.server.port == 8080
            assert loaded.llm.provider == "anthropic"
            assert loaded.llm.model == "claude-3"

    def test_from_dict(self):
        config = MCPConfig.from_dict({
            "server": {"name": "DictApp", "port": 9000},
            "llm": {"model": "gpt-4o-mini"},
        })
        assert config.server.name == "DictApp"
        assert config.server.port == 9000
        assert config.llm.model == "gpt-4o-mini"

    def test_load_defaults(self):
        config = MCPConfig.load()
        assert config.server.host == "0.0.0.0"

    def test_external_servers(self):
        config = MCPConfig.from_dict({
            "external_servers": [
                {"name": "test-server", "url": "http://localhost:5001", "transport": "sse"},
            ]
        })
        assert len(config.external_servers) == 1
        assert config.external_servers[0].name == "test-server"
