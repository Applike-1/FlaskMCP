"""
FlaskMCP - A general-purpose MCP (Model Context Protocol) framework
based on Flask and LangChain.

Inspired by the Fay digital human framework, FlaskMCP provides a unified
way to build MCP servers, clients, and AI agents with a Flask-based web
management interface.
"""

__version__ = "0.1.0"

from flask_mcp.core.app import FlaskMCPApp
from flask_mcp.core.config import MCPConfig
from flask_mcp.server.mcp_server import MCPServer
from flask_mcp.client.mcp_client import MCPClient
from flask_mcp.agent.agent_manager import AgentManager

__all__ = [
    "FlaskMCPApp",
    "MCPConfig",
    "MCPServer",
    "MCPClient",
    "AgentManager",
]
