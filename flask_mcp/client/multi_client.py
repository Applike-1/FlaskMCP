"""
MultiServerClient — manages connections to multiple external MCP servers.

Provides a unified interface to discover and call tools across all
connected servers, similar to langchain-mcp-adapters' MultiServerMCPClient.
"""

from __future__ import annotations

from typing import Any, Optional

from loguru import logger

from flask_mcp.client.mcp_client import MCPClient
from flask_mcp.core.config import MCPConfig, ExternalMCPServer


class MultiServerClient:
    """
    Manages multiple MCP server connections.

    Provides unified tool/resource/prompt discovery across all servers,
    with server-name-prefixed tool names to avoid collisions.
    """

    def __init__(self, config: MCPConfig):
        self.config = config
        self._clients: dict[str, MCPClient] = {}
        self._tool_server_map: dict[str, str] = {}  # tool_name -> server_name

    async def connect_all(self):
        """Connect to all configured external MCP servers."""
        for server_config in self.config.external_servers:
            if not server_config.enabled:
                continue
            await self.add_server(server_config)

    async def add_server(self, server_config: ExternalMCPServer) -> MCPClient:
        """Add and connect to a new MCP server."""
        client = MCPClient(server_config)
        try:
            await client.connect()
            self._clients[server_config.name] = client

            # Map tools to server
            tools = await client.list_tools()
            for tool in tools:
                tool_name = tool.get("name", "")
                self._tool_server_map[tool_name] = server_config.name

            logger.info(
                f"Connected to server '{server_config.name}' "
                f"with {len(tools)} tools"
            )
            return client
        except Exception as e:
            logger.error(f"Failed to connect to server '{server_config.name}': {e}")
            raise

    async def disconnect_all(self):
        """Disconnect from all servers."""
        for name, client in self._clients.items():
            try:
                await client.disconnect()
            except Exception as e:
                logger.error(f"Error disconnecting from '{name}': {e}")
        self._clients.clear()
        self._tool_server_map.clear()

    async def disconnect_server(self, name: str):
        """Disconnect from a specific server."""
        client = self._clients.pop(name, None)
        if client:
            await client.disconnect()
            # Remove tool mappings
            self._tool_server_map = {
                k: v for k, v in self._tool_server_map.items() if v != name
            }

    def get_client(self, name: str) -> Optional[MCPClient]:
        """Get client for a specific server."""
        return self._clients.get(name)

    async def list_all_tools(self) -> list[dict]:
        """List tools from all connected servers."""
        all_tools = []
        for name, client in self._clients.items():
            try:
                tools = await client.list_tools()
                for tool in tools:
                    tool["_server"] = name
                all_tools.extend(tools)
            except Exception as e:
                logger.error(f"Error listing tools from '{name}': {e}")
        return all_tools

    async def call_tool(self, name: str, arguments: dict[str, Any] = None) -> dict:
        """Call a tool, automatically routing to the correct server."""
        server_name = self._tool_server_map.get(name)
        if not server_name:
            raise KeyError(f"Tool not found on any server: {name}")

        client = self._clients.get(server_name)
        if not client:
            raise RuntimeError(f"Server not connected: {server_name}")

        return await client.call_tool(name, arguments)

    async def list_all_resources(self) -> list[dict]:
        """List resources from all connected servers."""
        all_resources = []
        for name, client in self._clients.items():
            try:
                resources = await client.list_resources()
                for r in resources:
                    r["_server"] = name
                all_resources.extend(resources)
            except Exception as e:
                logger.error(f"Error listing resources from '{name}': {e}")
        return all_resources

    async def list_all_prompts(self) -> list[dict]:
        """List prompts from all connected servers."""
        all_prompts = []
        for name, client in self._clients.items():
            try:
                prompts = await client.list_prompts()
                for p in prompts:
                    p["_server"] = name
                all_prompts.extend(prompts)
            except Exception as e:
                logger.error(f"Error listing prompts from '{name}': {e}")
        return all_prompts

    @property
    def connected_servers(self) -> list[str]:
        return list(self._clients.keys())

    @property
    def server_count(self) -> int:
        return len(self._clients)

    def __repr__(self):
        return f"MultiServerClient(servers={self.connected_servers})"
