"""
MCPServer — Flask-based MCP protocol server.

Implements the Model Context Protocol over Flask, supporting both
SSE and Streamable HTTP transports. Handles JSON-RPC 2.0 messages
for tool listing/calling, resource reading, and prompt management.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import re
from typing import TYPE_CHECKING, Any, Optional

from flask import Blueprint, Flask, Response, jsonify, request
from loguru import logger

from flask_mcp.server.transport import SSETransport, StreamableHTTPTransport, JSONRPCMessage

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


class MCPServer:
    """
    MCP protocol server built on Flask.

    Exposes MCP endpoints:
      - GET  /mcp/sse        — SSE transport connection
      - POST /mcp/message    — SSE transport message endpoint
      - POST /mcp            — Streamable HTTP transport
      - GET  /mcp            — Server info / capabilities
    """

    PROTOCOL_VERSION = "2024-11-05"

    def __init__(self, app: "FlaskMCPApp"):
        self.app = app
        self.config = app.config.server
        self.sse_transport = SSETransport()
        self.http_transport = StreamableHTTPTransport(
            json_response=self.config.json_response,
        )
        self._capabilities = {
            "tools": {"listChanged": True},
            "resources": {"subscribe": True, "listChanged": True},
            "prompts": {"listChanged": True},
            "logging": {},
        }

    def register_routes(self, flask_app: Flask):
        """Register MCP protocol routes on the Flask app."""
        mcp_bp = Blueprint("mcp", __name__, url_prefix="/mcp")

        # --- SSE Transport ---
        @mcp_bp.route("/sse", methods=["GET"])
        def sse_connect():
            """Establish SSE connection."""
            session_id = self.sse_transport.create_session()
            logger.info(f"New SSE connection: {session_id}")
            return self.sse_transport.stream(session_id)

        @mcp_bp.route("/message", methods=["POST"])
        def sse_message():
            """Handle message from SSE client."""
            session_id = request.args.get("session_id", "")
            data = request.get_json()
            if not data:
                return jsonify(JSONRPCMessage.error(-32700, "Parse error")), 400

            result = self._handle_jsonrpc(data)

            # Send response via SSE if session exists
            if session_id:
                self.sse_transport.send_event(session_id, "message", result)
                return jsonify({"status": "accepted"}), 202
            return jsonify(result)

        # --- Streamable HTTP Transport ---
        @mcp_bp.route("", methods=["POST"])
        @mcp_bp.route("/", methods=["POST"])
        def http_endpoint():
            """Handle Streamable HTTP MCP request."""
            data = request.get_json()
            if not data:
                return jsonify(JSONRPCMessage.error(-32700, "Parse error")), 400
            return self.http_transport.handle_request(data, self._handle_jsonrpc)

        # --- Server info ---
        @mcp_bp.route("", methods=["GET"])
        @mcp_bp.route("/", methods=["GET"])
        def server_info():
            """Return server capabilities and info."""
            return jsonify({
                "name": self.app.name,
                "version": "0.1.0",
                "protocolVersion": self.PROTOCOL_VERSION,
                "capabilities": self._capabilities,
                "tools": len(self.app.tool_registry.list_tools()),
                "resources": len(self.app.resource_registry.list_resources()),
                "prompts": len(self.app.prompt_registry.list_prompts()),
            })

        flask_app.register_blueprint(mcp_bp)
        logger.info("MCP routes registered at /mcp")

    # ------------------------------------------------------------------
    # JSON-RPC dispatcher
    # ------------------------------------------------------------------

    def _handle_jsonrpc(self, data: dict) -> dict:
        """Dispatch a JSON-RPC 2.0 request to the appropriate handler."""
        method = data.get("method", "")
        params = data.get("params", {})
        msg_id = data.get("id")

        handler_map = {
            "initialize": self._handle_initialize,
            "ping": self._handle_ping,
            "tools/list": self._handle_tools_list,
            "tools/call": self._handle_tools_call,
            "resources/list": self._handle_resources_list,
            "resources/read": self._handle_resources_read,
            "prompts/list": self._handle_prompts_list,
            "prompts/get": self._handle_prompts_get,
            "completion/complete": self._handle_completion,
            "logging/setLevel": self._handle_set_log_level,
        }

        handler = handler_map.get(method)
        if handler is None:
            # Notifications (no id) are silently accepted
            if msg_id is None:
                return {}
            return JSONRPCMessage.error(-32601, f"Method not found: {method}", msg_id)

        try:
            result = handler(params)
            if msg_id is not None:
                return JSONRPCMessage.response(result, msg_id)
            return {}
        except Exception as e:
            logger.error(f"Error handling {method}: {e}")
            return JSONRPCMessage.error(-32603, str(e), msg_id)

    # ------------------------------------------------------------------
    # MCP protocol handlers
    # ------------------------------------------------------------------

    def _handle_initialize(self, params: dict) -> dict:
        """Handle initialize request."""
        return {
            "protocolVersion": self.PROTOCOL_VERSION,
            "capabilities": self._capabilities,
            "serverInfo": {
                "name": self.app.name,
                "version": "0.1.0",
            },
        }

    def _handle_ping(self, params: dict) -> dict:
        return {}

    def _handle_tools_list(self, params: dict) -> dict:
        """Return list of available tools."""
        tools = self.app.tool_registry.list_tools()
        return {"tools": [t.to_mcp_dict() for t in tools]}

    def _handle_tools_call(self, params: dict) -> dict:
        """Execute a tool and return the result."""
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})

        tool_def = self.app.tool_registry.get(tool_name)
        if not tool_def:
            raise ValueError(f"Tool not found: {tool_name}")

        # Run the tool (handle both sync and async)
        func = tool_def.func
        try:
            if inspect.iscoroutinefunction(func):
                loop = asyncio.new_event_loop()
                result = loop.run_until_complete(func(**arguments))
                loop.close()
            else:
                result = func(**arguments)
        except Exception as e:
            return {
                "content": [{"type": "text", "text": f"Error: {e}"}],
                "isError": True,
            }

        # Format result as MCP content
        if isinstance(result, (dict, list)):
            content = [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]
        elif isinstance(result, str):
            content = [{"type": "text", "text": result}]
        else:
            content = [{"type": "text", "text": json.dumps(result, ensure_ascii=False, default=str)}]

        return {"content": content, "isError": False}

    def _handle_resources_list(self, params: dict) -> dict:
        """Return list of available resources."""
        resources = self.app.resource_registry.list_resources()
        return {"resources": [r.to_mcp_dict() for r in resources]}

    def _handle_resources_read(self, params: dict) -> dict:
        """Read a resource."""
        uri = params.get("uri", "")
        resource_def = self.app.resource_registry.get(uri)

        if not resource_def:
            # Try pattern matching for templated URIs
            resource_def, kwargs = self._match_resource_uri(uri)
            if not resource_def:
                raise ValueError(f"Resource not found: {uri}")
        else:
            kwargs = {}

        func = resource_def.func
        try:
            if inspect.iscoroutinefunction(func):
                loop = asyncio.new_event_loop()
                result = loop.run_until_complete(func(**kwargs))
                loop.close()
            else:
                result = func(**kwargs)
        except Exception as e:
            raise ValueError(f"Error reading resource {uri}: {e}")

        return {
            "contents": [{
                "uri": uri,
                "mimeType": resource_def.mime_type,
                "text": str(result),
            }],
        }

    def _match_resource_uri(self, uri: str):
        """Match a URI against registered resource templates."""
        for res_uri, res_def in self.app.resource_registry._resources.items():
            # Convert template like "file://docs/{name}" to regex
            pattern = re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", re.escape(res_uri))
            pattern = pattern.replace(r"\{", "{").replace(r"\}", "}")
            # Unescape the named groups
            pattern = re.sub(r"\\(?P)", r"(?P", pattern)
            match = re.fullmatch(pattern, uri)
            if match:
                return res_def, match.groupdict()
        return None, {}

    def _handle_prompts_list(self, params: dict) -> dict:
        """Return list of available prompts."""
        prompts = self.app.prompt_registry.list_prompts()
        return {"prompts": [p.to_mcp_dict() for p in prompts]}

    def _handle_prompts_get(self, params: dict) -> dict:
        """Get and render a prompt."""
        prompt_name = params.get("name", "")
        arguments = params.get("arguments", {})

        prompt_def = self.app.prompt_registry.get(prompt_name)
        if not prompt_def:
            raise ValueError(f"Prompt not found: {prompt_name}")

        func = prompt_def.func
        try:
            if inspect.iscoroutinefunction(func):
                loop = asyncio.new_event_loop()
                result = loop.run_until_complete(func(**arguments))
                loop.close()
            else:
                result = func(**arguments)
        except Exception as e:
            raise ValueError(f"Error rendering prompt {prompt_name}: {e}")

        # Format as MCP prompt messages
        if isinstance(result, str):
            messages = [{"role": "user", "content": {"type": "text", "text": result}}]
        elif isinstance(result, list):
            messages = result
        else:
            messages = [{"role": "user", "content": {"type": "text", "text": str(result)}}]

        return {"description": prompt_def.description, "messages": messages}

    def _handle_completion(self, params: dict) -> dict:
        """Handle completion requests."""
        return {"completion": {"values": [], "total": 0, "hasMore": False}}

    def _handle_set_log_level(self, params: dict) -> dict:
        """Handle log level setting."""
        level = params.get("level", "info")
        logger.info(f"Log level set to: {level}")
        return {}
