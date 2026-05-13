"""
MCPClient — connects to a single external MCP server.

Supports SSE and Streamable HTTP transports.
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Optional

import httpx
from loguru import logger

from flask_mcp.core.config import ExternalMCPServer
from flask_mcp.core.exceptions import ServerConnectionError


class MCPClient:
    """
    Client for connecting to a single MCP server.

    Handles JSON-RPC 2.0 communication, tool discovery, tool calling,
    resource reading, and prompt fetching.
    """

    def __init__(self, server_config: ExternalMCPServer):
        self.config = server_config
        self.name = server_config.name
        self.url = server_config.url
        self.transport = server_config.transport
        self.headers = server_config.headers.copy()
        self._http_client: Optional[httpx.AsyncClient] = None
        self._initialized = False
        self._server_info: dict = {}
        self._capabilities: dict = {}

    async def connect(self):
        """Establish connection and initialize the MCP session."""
        if self._initialized:
            return

        self._http_client = httpx.AsyncClient(
            base_url=self.url,
            headers=self.headers,
            timeout=30.0,
        )

        try:
            result = await self._send_request("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {
                    "name": "FlaskMCP-Client",
                    "version": "0.1.0",
                },
            })
            self._server_info = result.get("serverInfo", {})
            self._capabilities = result.get("capabilities", {})
            self._initialized = True

            # Send initialized notification
            await self._send_notification("notifications/initialized", {})

            logger.info(
                f"Connected to MCP server: {self.name} "
                f"({self._server_info.get('name', 'unknown')})"
            )
        except Exception as e:
            raise ServerConnectionError(self.url, str(e))

    async def disconnect(self):
        """Close the connection."""
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None
        self._initialized = False
        logger.info(f"Disconnected from MCP server: {self.name}")

    async def list_tools(self) -> list[dict]:
        """List available tools on the remote server."""
        await self._ensure_connected()
        result = await self._send_request("tools/list", {})
        return result.get("tools", [])

    async def call_tool(self, name: str, arguments: dict[str, Any] = None) -> dict:
        """Call a tool on the remote server."""
        await self._ensure_connected()
        result = await self._send_request("tools/call", {
            "name": name,
            "arguments": arguments or {},
        })
        return result

    async def list_resources(self) -> list[dict]:
        """List available resources on the remote server."""
        await self._ensure_connected()
        result = await self._send_request("resources/list", {})
        return result.get("resources", [])

    async def read_resource(self, uri: str) -> dict:
        """Read a resource from the remote server."""
        await self._ensure_connected()
        result = await self._send_request("resources/read", {"uri": uri})
        return result

    async def list_prompts(self) -> list[dict]:
        """List available prompts on the remote server."""
        await self._ensure_connected()
        result = await self._send_request("prompts/list", {})
        return result.get("prompts", [])

    async def get_prompt(self, name: str, arguments: dict[str, Any] = None) -> dict:
        """Get a prompt from the remote server."""
        await self._ensure_connected()
        result = await self._send_request("prompts/get", {
            "name": name,
            "arguments": arguments or {},
        })
        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _ensure_connected(self):
        if not self._initialized:
            await self.connect()

    async def _send_request(self, method: str, params: dict) -> dict:
        """Send a JSON-RPC request and return the result."""
        msg_id = str(uuid.uuid4())
        payload = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
            "id": msg_id,
        }

        if self.transport in ("sse", "streamable-http"):
            return await self._send_http(payload)
        else:
            raise ValueError(f"Unsupported transport: {self.transport}")

    async def _send_http(self, payload: dict) -> dict:
        """Send via HTTP POST."""
        if not self._http_client:
            raise RuntimeError("HTTP client not initialized")

        # Determine endpoint path
        path = "/mcp" if self.transport == "streamable-http" else "/mcp/message"

        response = await self._http_client.post(
            path,
            json=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        response.raise_for_status()
        data = response.json()

        if "error" in data:
            error = data["error"]
            raise RuntimeError(f"MCP error [{error.get('code')}]: {error.get('message')}")

        return data.get("result", data)

    async def _send_notification(self, method: str, params: dict):
        """Send a JSON-RPC notification (no id, no response expected)."""
        payload = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
        }
        if self.transport in ("sse", "streamable-http"):
            if self._http_client:
                path = "/mcp" if self.transport == "streamable-http" else "/mcp/message"
                try:
                    await self._http_client.post(path, json=payload)
                except Exception:
                    pass  # Notifications are fire-and-forget

    def __repr__(self):
        return f"MCPClient(name={self.name!r}, url={self.url!r}, connected={self._initialized})"
