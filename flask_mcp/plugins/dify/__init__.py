"""
FlaskMCP Dify Plugin — integrate Dify backend as MCP capability.

Connects to a Dify instance and exposes Chat / Completion / Workflow
as standard MCP tools that any MCP client or LangChain Agent can call.

Usage:
    from flask_mcp import FlaskMCPApp
    from flask_mcp.plugins.dify import DifyPlugin, DifyConfig

    app = FlaskMCPApp("MyApp")
    app.plugin_manager.register(DifyPlugin(config=DifyConfig(
        base_url="http://localhost",
        api_key="app-xxxx",
    )))
    app.run()
"""

from flask_mcp.plugins.dify.plugin import DifyPlugin
from flask_mcp.plugins.dify.config import DifyConfig
from flask_mcp.plugins.dify.service import DifyService

__all__ = [
    "DifyPlugin",
    "DifyConfig",
    "DifyService",
]
