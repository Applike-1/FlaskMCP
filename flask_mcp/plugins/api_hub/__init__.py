"""
FlaskMCP API Hub Plugin — integration bus for all capabilities.

The API Hub discovers all registered connectors (MCP tools) and
provides a unified way to call any capability or chain them into
pipelines.

Usage:
    from flask_mcp import FlaskMCPApp
    from flask_mcp.plugins.api_hub import ApiHubPlugin, ApiHubConfig

    app = FlaskMCPApp("MyApp")
    # Register other plugins first (TTS, Dify, DigitalHuman, ...)
    # Then register API Hub last so it can discover all connectors
    app.plugin_manager.register(ApiHubPlugin(config=ApiHubConfig()))
    app.run()
"""

from flask_mcp.plugins.api_hub.plugin import ApiHubPlugin
from flask_mcp.plugins.api_hub.config import ApiHubConfig
from flask_mcp.plugins.api_hub.service import ApiHubService

__all__ = [
    "ApiHubPlugin",
    "ApiHubConfig",
    "ApiHubService",
]
