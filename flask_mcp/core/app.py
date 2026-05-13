"""
FlaskMCPApp — the main application class that ties everything together.

Usage:
    app = FlaskMCPApp("MyApp")

    @app.tool()
    def add(a: int, b: int) -> int:
        '''Add two numbers'''
        return a + b

    @app.resource("file://docs/{name}")
    def read_doc(name: str) -> str:
        '''Read a document'''
        return f"Content of {name}"

    @app.prompt()
    def greet(name: str) -> str:
        '''Greet someone'''
        return f"Hello {name}!"

    app.run()
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Callable, Optional

from loguru import logger

from flask_mcp.core.config import MCPConfig
from flask_mcp.core.registry import ToolRegistry, ResourceRegistry, PromptRegistry


class FlaskMCPApp:
    """
    The central application object for FlaskMCP.

    Provides decorator-based registration for tools, resources, and prompts,
    manages the Flask web server, MCP server, MCP client connections,
    LangChain agent, and the web management UI.
    """

    def __init__(
        self,
        name: str = "FlaskMCP",
        config: Optional[MCPConfig] = None,
        config_path: Optional[str | Path] = None,
    ):
        self.name = name
        self.config = config or MCPConfig.load(config_path)

        # Registries
        self.tool_registry = ToolRegistry()
        self.resource_registry = ResourceRegistry()
        self.prompt_registry = PromptRegistry()

        # Lazy-initialized components
        self._mcp_server = None
        self._mcp_client = None
        self._agent_manager = None
        self._flask_app = None
        self._plugin_manager = None

        logger.info(f"FlaskMCPApp '{self.name}' initialized")

    # ------------------------------------------------------------------
    # Decorator API (the primary user-facing interface)
    # ------------------------------------------------------------------

    def tool(
        self,
        func: Optional[Callable] = None,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[list[str]] = None,
    ) -> Callable:
        """Register a function as an MCP tool."""
        return self.tool_registry.register(
            func, name=name, description=description, tags=tags
        )

    def resource(
        self,
        uri: Optional[str] = None,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
        mime_type: str = "text/plain",
        tags: Optional[list[str]] = None,
    ) -> Callable:
        """Register a function as an MCP resource."""
        return self.resource_registry.register(
            uri, name=name, description=description, mime_type=mime_type, tags=tags
        )

    def prompt(
        self,
        func: Optional[Callable] = None,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[list[str]] = None,
    ) -> Callable:
        """Register a function as an MCP prompt."""
        return self.prompt_registry.register(
            func, name=name, description=description, tags=tags
        )

    # ------------------------------------------------------------------
    # Component accessors (lazy initialization)
    # ------------------------------------------------------------------

    @property
    def mcp_server(self):
        """Get or create the MCP server."""
        if self._mcp_server is None:
            from flask_mcp.server.mcp_server import MCPServer
            self._mcp_server = MCPServer(self)
        return self._mcp_server

    @property
    def mcp_client(self):
        """Get or create the MCP client."""
        if self._mcp_client is None:
            from flask_mcp.client.multi_client import MultiServerClient
            self._mcp_client = MultiServerClient(self.config)
        return self._mcp_client

    @property
    def agent_manager(self):
        """Get or create the agent manager."""
        if self._agent_manager is None:
            from flask_mcp.agent.agent_manager import AgentManager
            self._agent_manager = AgentManager(self)
        return self._agent_manager

    @property
    def flask_app(self):
        """Get or create the Flask app."""
        if self._flask_app is None:
            self._flask_app = self._create_flask_app()
        return self._flask_app

    @property
    def plugin_manager(self):
        """Get or create the plugin manager."""
        if self._plugin_manager is None:
            from flask_mcp.plugins.base import PluginManager
            self._plugin_manager = PluginManager(self)
        return self._plugin_manager

    # ------------------------------------------------------------------
    # Flask app creation
    # ------------------------------------------------------------------

    def _create_flask_app(self):
        """Create and configure the Flask application."""
        from flask import Flask
        from flask_cors import CORS

        flask_app = Flask(
            self.name,
            static_folder=str(Path(__file__).parent.parent / "web" / "static"),
            template_folder=str(Path(__file__).parent.parent / "web" / "templates"),
        )
        flask_app.config["SECRET_KEY"] = self.config.server.secret_key

        CORS(flask_app, origins=self.config.server.cors_origins)

        # Register MCP protocol routes
        self.mcp_server.register_routes(flask_app)

        # Register web admin UI
        if self.config.web_ui.enabled:
            from flask_mcp.web.admin import create_admin_blueprint
            admin_bp = create_admin_blueprint(self)
            flask_app.register_blueprint(admin_bp, url_prefix="/admin")

        # Register API routes
        self._register_api_routes(flask_app)

        return flask_app

    def _register_api_routes(self, flask_app):
        """Register REST API routes for programmatic access."""
        from flask import jsonify, request

        @flask_app.route("/api/health", methods=["GET"])
        def health():
            return jsonify({
                "status": "ok",
                "name": self.name,
                "version": "0.1.0",
                "tools": len(self.tool_registry.list_tools()),
                "resources": len(self.resource_registry.list_resources()),
                "prompts": len(self.prompt_registry.list_prompts()),
            })

        @flask_app.route("/api/tools", methods=["GET"])
        def list_tools():
            tools = self.tool_registry.list_tools()
            return jsonify([t.to_mcp_dict() for t in tools])

        @flask_app.route("/api/tools/<tool_name>/call", methods=["POST"])
        def call_tool(tool_name: str):
            data = request.get_json() or {}
            arguments = data.get("arguments", {})
            try:
                loop = asyncio.new_event_loop()
                result = loop.run_until_complete(
                    self.tool_registry.call(tool_name, arguments)
                )
                loop.close()
                return jsonify({"result": result})
            except KeyError:
                return jsonify({"error": f"Tool not found: {tool_name}"}), 404
            except Exception as e:
                return jsonify({"error": str(e)}), 500

        @flask_app.route("/api/resources", methods=["GET"])
        def list_resources():
            resources = self.resource_registry.list_resources()
            return jsonify([r.to_mcp_dict() for r in resources])

        @flask_app.route("/api/prompts", methods=["GET"])
        def list_prompts():
            prompts = self.prompt_registry.list_prompts()
            return jsonify([p.to_mcp_dict() for p in prompts])

        @flask_app.route("/api/chat", methods=["POST"])
        def chat():
            """Chat endpoint that uses the LangChain agent."""
            data = request.get_json() or {}
            message = data.get("message", "")
            session_id = data.get("session_id", "default")
            if not message:
                return jsonify({"error": "message is required"}), 400
            try:
                loop = asyncio.new_event_loop()
                response = loop.run_until_complete(
                    self.agent_manager.chat(message, session_id=session_id)
                )
                loop.close()
                return jsonify({"response": response})
            except Exception as e:
                logger.error(f"Chat error: {e}")
                return jsonify({"error": str(e)}), 500

        @flask_app.route("/api/config", methods=["GET"])
        def get_config():
            return jsonify(self.config.model_dump())

    # ------------------------------------------------------------------
    # Run
    # ------------------------------------------------------------------

    def run(self, host: Optional[str] = None, port: Optional[int] = None, debug: Optional[bool] = None):
        """Start the FlaskMCP application."""
        host = host or self.config.server.host
        port = port or self.config.server.port
        debug = debug if debug is not None else self.config.server.debug

        # Load plugins
        if self.config.plugins.enabled and self.config.plugins.auto_load:
            self.plugin_manager.load_all()

        logger.info(f"Starting FlaskMCP '{self.name}' on {host}:{port}")
        logger.info(f"  Tools:     {len(self.tool_registry.list_tools())}")
        logger.info(f"  Resources: {len(self.resource_registry.list_resources())}")
        logger.info(f"  Prompts:   {len(self.prompt_registry.list_prompts())}")
        logger.info(f"  Transport: {self.config.server.transport}")
        logger.info(f"  Admin UI:  http://{host}:{port}/admin")
        logger.info(f"  MCP endpoint: http://{host}:{port}/mcp")

        self.flask_app.run(host=host, port=port, debug=debug)
