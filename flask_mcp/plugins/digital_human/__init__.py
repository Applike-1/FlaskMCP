"""
FlaskMCP Digital Human Plugin — image-driven talking-head avatar.

Supports:
  - Builtin mode: browser-side CSS/JS face animation (zero dependency)
  - Backend mode: SadTalker / MuseTalk / LivePortrait API

Usage:
    from flask_mcp import FlaskMCPApp
    from flask_mcp.plugins.digital_human import DigitalHumanPlugin, DigitalHumanConfig

    app = FlaskMCPApp("MyApp")
    app.plugin_manager.register(DigitalHumanPlugin(config=DigitalHumanConfig(
        avatar_dir="static/avatars",
        default_avatar="my_avatar.png",
    )))
    app.run()
"""

from flask_mcp.plugins.digital_human.plugin import DigitalHumanPlugin
from flask_mcp.plugins.digital_human.config import DigitalHumanConfig
from flask_mcp.plugins.digital_human.service import DigitalHumanService

__all__ = [
    "DigitalHumanPlugin",
    "DigitalHumanConfig",
    "DigitalHumanService",
]
