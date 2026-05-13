"""
FlaskMCP Web Admin — management dashboard blueprint.

Provides a web-based UI for:
- Monitoring tools, resources, prompts
- Managing external MCP server connections
- Testing tool calls
- Chat interface for the LangChain agent
- Plugin management
- Configuration management
"""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

from flask import Blueprint, jsonify, render_template, request, send_from_directory
from loguru import logger

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


def create_admin_blueprint(app: "FlaskMCPApp") -> Blueprint:
    """Create the admin blueprint with all management routes."""
    admin = Blueprint(
        "admin",
        __name__,
        template_folder="templates",
        static_folder="static",
        static_url_path="/admin/static",
    )

    # ------------------------------------------------------------------
    # Pages
    # ------------------------------------------------------------------

    @admin.route("/")
    def dashboard():
        """Main dashboard page."""
        return render_template("admin/dashboard.html", app_name=app.name)

    # ------------------------------------------------------------------
    # API endpoints for the admin UI
    # ------------------------------------------------------------------

    @admin.route("/api/overview", methods=["GET"])
    def api_overview():
        """Get system overview data."""
        return jsonify({
            "app_name": app.name,
            "tools_count": len(app.tool_registry.list_tools()),
            "resources_count": len(app.resource_registry.list_resources()),
            "prompts_count": len(app.prompt_registry.list_prompts()),
            "plugins_count": len(app.plugin_manager.list_plugins()),
            "external_servers": len(app.config.external_servers),
            "agent_enabled": app.config.agent.enabled,
            "llm_provider": app.config.llm.provider,
            "llm_model": app.config.llm.model,
        })

    @admin.route("/api/tools", methods=["GET"])
    def api_tools():
        """List all tools with details."""
        tools = app.tool_registry.list_tools(include_disabled=True)
        return jsonify([
            {
                "name": t.name,
                "description": t.description,
                "inputSchema": t.input_schema,
                "tags": t.tags,
                "enabled": t.enabled,
            }
            for t in tools
        ])

    @admin.route("/api/tools/<name>/call", methods=["POST"])
    def api_call_tool(name: str):
        """Test-call a tool from the admin UI."""
        data = request.get_json() or {}
        arguments = data.get("arguments", {})
        try:
            loop = asyncio.new_event_loop()
            result = loop.run_until_complete(app.tool_registry.call(name, arguments))
            loop.close()
            return jsonify({"success": True, "result": result})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    @admin.route("/api/tools/<name>/toggle", methods=["POST"])
    def api_toggle_tool(name: str):
        """Enable/disable a tool."""
        tool = app.tool_registry.get(name)
        if not tool:
            return jsonify({"error": "Tool not found"}), 404
        tool.enabled = not tool.enabled
        return jsonify({"name": name, "enabled": tool.enabled})

    @admin.route("/api/resources", methods=["GET"])
    def api_resources():
        """List all resources."""
        resources = app.resource_registry.list_resources(include_disabled=True)
        return jsonify([
            {
                "uri": r.uri,
                "name": r.name,
                "description": r.description,
                "mimeType": r.mime_type,
                "tags": r.tags,
                "enabled": r.enabled,
            }
            for r in resources
        ])

    @admin.route("/api/prompts", methods=["GET"])
    def api_prompts():
        """List all prompts."""
        prompts = app.prompt_registry.list_prompts(include_disabled=True)
        return jsonify([
            {
                "name": p.name,
                "description": p.description,
                "arguments": p.arguments,
                "tags": p.tags,
                "enabled": p.enabled,
            }
            for p in prompts
        ])

    @admin.route("/api/plugins", methods=["GET"])
    def api_plugins():
        """List loaded plugins."""
        return jsonify(app.plugin_manager.list_plugins())

    @admin.route("/api/servers", methods=["GET"])
    def api_servers():
        """List configured external MCP servers."""
        servers = []
        for s in app.config.external_servers:
            servers.append({
                "name": s.name,
                "url": s.url,
                "transport": s.transport,
                "enabled": s.enabled,
            })
        return jsonify(servers)

    @admin.route("/api/agent/status", methods=["GET"])
    def api_agent_status():
        """Get agent status."""
        return jsonify(app.agent_manager.get_status())

    @admin.route("/api/agent/chat", methods=["POST"])
    def api_agent_chat():
        """Chat with the agent from the admin UI."""
        data = request.get_json() or {}
        message = data.get("message", "")
        session_id = data.get("session_id", "admin")
        if not message:
            return jsonify({"error": "message is required"}), 400
        try:
            loop = asyncio.new_event_loop()
            response = loop.run_until_complete(
                app.agent_manager.chat(message, session_id=session_id)
            )
            loop.close()
            return jsonify({"response": response})
        except Exception as e:
            logger.error(f"Admin chat error: {e}")
            return jsonify({"error": str(e)}), 500

    @admin.route("/api/config", methods=["GET"])
    def api_config():
        """Get current config (sensitive fields redacted)."""
        config = app.config.model_dump()
        # Redact API keys
        if "llm" in config and "api_key" in config["llm"]:
            key = config["llm"]["api_key"]
            if key:
                config["llm"]["api_key"] = key[:8] + "..." if len(key) > 8 else "***"
        return jsonify(config)

    # ------------------------------------------------------------------
    # Audio file serving (for TTS playback)
    # ------------------------------------------------------------------

    @admin.route("/audio/<path:filename>")
    def serve_audio(filename):
        """Serve generated TTS audio files."""
        import os
        # Try to get audio_dir from TTS plugin config
        tts_plugin = app.plugin_manager.get_plugin("tts")
        if tts_plugin and hasattr(tts_plugin, "_config"):
            audio_dir = os.path.abspath(tts_plugin._config.audio_dir)
        else:
            audio_dir = os.path.abspath("static/audio")
        return send_from_directory(audio_dir, filename)

    return admin
