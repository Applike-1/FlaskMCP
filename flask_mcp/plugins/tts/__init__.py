"""
FlaskMCP TTS Plugin — engine-agnostic Text-to-Speech capability.

The TTS plugin does NOT ship any vendor-specific TTS engine.
Users must provide a ``TTSEngine`` subclass that wraps whichever
TTS backend they are licensed to use (Alibaba Tongyi, Tencent Cloud,
Baidu, CosyVoice, GPT-SoVITS, VITS, etc.).

Provides MCP tools for:
- Generating audio from text (via pluggable engine)
- Listing available voices
- Book role-based multi-voice synthesis
- Audio-text timeline mapping
- Optional Alibaba Cloud OSS upload

Usage:
    from flask_mcp import FlaskMCPApp
    from flask_mcp.plugins.tts import TTSPlugin, TTSConfig
    from my_engine import MyCloudTTSEngine  # your own implementation

    engine = MyCloudTTSEngine(api_key="...")
    app = FlaskMCPApp("MyApp")
    app.plugin_manager.register(TTSPlugin(config=TTSConfig(), engine=engine))
    app.run()
"""

from flask_mcp.plugins.tts.plugin import TTSPlugin
from flask_mcp.plugins.tts.config import TTSConfig, OSSConfig, BookRoleConfig
from flask_mcp.plugins.tts.service import TTSService, TTSEngine, DummyTTSEngine

# Lazy-import EdgeTTSEngine so it doesn't fail when edge-tts is not installed.
def __getattr__(name):
    if name == "EdgeTTSEngine":
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        return EdgeTTSEngine
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "TTSPlugin",
    "TTSConfig",
    "OSSConfig",
    "BookRoleConfig",
    "TTSService",
    "TTSEngine",
    "DummyTTSEngine",
    "EdgeTTSEngine",
]
