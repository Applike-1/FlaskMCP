"""
FlaskMCP Video Plugin — multi-engine video generation capability.

Engine-agnostic: register any number of video backends (SadTalker,
MuseTalk, LivePortrait, Wav2Lip, etc.) and switch at runtime.

Usage:
    from flask_mcp.plugins.video import VideoPlugin, VideoConfig
    from flask_mcp.plugins.video.engines import (
        VideoEngineRegistry, SadTalkerEngine, MuseTalkEngine,
    )

    reg = VideoEngineRegistry()
    reg.register("sadtalker", SadTalkerEngine(api_url="http://localhost:7860"), default=True)
    reg.register("musetalk", MuseTalkEngine(api_url="http://localhost:8080"))

    app.plugin_manager.register(VideoPlugin(engine_registry=reg))
"""

from flask_mcp.plugins.video.plugin import VideoPlugin
from flask_mcp.plugins.video.config import VideoConfig
from flask_mcp.plugins.video.engines import (
    VideoEngine,
    VideoEngineRegistry,
    SadTalkerEngine,
    MuseTalkEngine,
    LivePortraitEngine,
    Wav2LipEngine,
)

__all__ = [
    "VideoPlugin", "VideoConfig",
    "VideoEngine", "VideoEngineRegistry",
    "SadTalkerEngine", "MuseTalkEngine", "LivePortraitEngine", "Wav2LipEngine",
]
