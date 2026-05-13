#!/usr/bin/env python3
"""
FlaskMCP — Open-Source AI Capability Platform
==============================================

A fully decoupled, plugin-based platform that unifies AI capabilities
behind the Model Context Protocol (MCP). Every capability uses an
abstract Engine interface — swap backends without touching business code.

Capabilities
------------
  🔊  TTS         EdgeTTS · CosyVoice · GPT-SoVITS · Azure
  🧠  LLM         DeepSeek · OpenAI · Claude · Qwen
  🎥  Video       SadTalker · MuseTalk · LivePortrait · Wav2Lip
  🤖  Dify        Chat · Completion · Workflow
  🧑  DigitalHuman  Avatar-driven talking-head animation
  🔗  API Hub     Unified connector discovery & pipeline orchestration

Quick Start
-----------
  1. cp .env.example .env          # fill in your API keys
  2. pip install -e ".[all]"       # install with all extras
  3. python main.py                # launch the platform
  4. open http://localhost:5000    # admin dashboard

MCP Endpoints
-------------
  SSE transport:           http://localhost:5000/mcp/sse
  Streamable HTTP:   POST  http://localhost:5000/mcp

Connect from Claude Desktop, Cursor, Windsurf, or any MCP client.

Architecture
------------
  main.py  (you are here)
    ├─ load .env
    ├─ build engine registries   (LLM / TTS / Video — all pluggable)
    ├─ create FlaskMCPApp
    ├─ register plugins          (order matters: Hub goes last)
    └─ app.run()

License: MIT
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger

# ---------------------------------------------------------------------------
# 0. Environment
# ---------------------------------------------------------------------------

load_dotenv()  # .env file in project root

# ---------------------------------------------------------------------------
# 1. Imports — framework + all plugins
# ---------------------------------------------------------------------------

from flask import redirect, send_from_directory

from flask_mcp import FlaskMCPApp, MCPConfig
from flask_mcp.core.config import LLMConfig as CoreLLMConfig, AgentConfig

# Plugins
from flask_mcp.plugins.tts import TTSPlugin, TTSConfig
from flask_mcp.plugins.tts.engines import EdgeTTSEngine
from flask_mcp.plugins.llm import LLMPlugin, LLMConfig
from flask_mcp.plugins.llm.engines import (
    LLMEngineRegistry, DeepSeekEngine, OpenAIEngine, AnthropicEngine, QwenEngine,
)
from flask_mcp.plugins.video import VideoPlugin, VideoConfig
from flask_mcp.plugins.video.engines import (
    VideoEngineRegistry, SadTalkerEngine, MuseTalkEngine, LivePortraitEngine, Wav2LipEngine,
)
from flask_mcp.plugins.dify import DifyPlugin, DifyConfig
from flask_mcp.plugins.digital_human import DigitalHumanPlugin, DigitalHumanConfig
from flask_mcp.plugins.api_hub import ApiHubPlugin, ApiHubConfig


# ═══════════════════════════════════════════════════════════════════════════
# 2. Engine Registries  — add / remove backends here, zero code change elsewhere
# ═══════════════════════════════════════════════════════════════════════════

def build_llm_registry() -> LLMEngineRegistry:
    """Auto-detect API keys and register available LLM engines."""
    reg = LLMEngineRegistry()

    if os.getenv("DEEPSEEK_API_KEY"):
        reg.register("deepseek", DeepSeekEngine(
            api_key=os.environ["DEEPSEEK_API_KEY"],
            base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            default_model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        ), default=True)

    if os.getenv("OPENAI_API_KEY"):
        reg.register("openai", OpenAIEngine(
            api_key=os.environ["OPENAI_API_KEY"],
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com"),
            default_model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        ), default=not os.getenv("DEEPSEEK_API_KEY"))

    if os.getenv("ANTHROPIC_API_KEY"):
        reg.register("claude", AnthropicEngine(
            api_key=os.environ["ANTHROPIC_API_KEY"],
            default_model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514"),
        ))

    if os.getenv("QWEN_API_KEY"):
        reg.register("qwen", QwenEngine(
            api_key=os.environ["QWEN_API_KEY"],
            default_model=os.getenv("QWEN_MODEL", "qwen-plus"),
        ))

    return reg


def build_video_registry() -> VideoEngineRegistry:
    """Auto-detect API URLs and register available video engines."""
    reg = VideoEngineRegistry()

    if os.getenv("SADTALKER_URL"):
        reg.register("sadtalker", SadTalkerEngine(
            api_url=os.environ["SADTALKER_URL"],
        ), default=True)

    if os.getenv("MUSETALK_URL"):
        reg.register("musetalk", MuseTalkEngine(
            api_url=os.environ["MUSETALK_URL"],
        ))

    if os.getenv("LIVEPORTRAIT_URL"):
        reg.register("liveportrait", LivePortraitEngine(
            api_url=os.environ["LIVEPORTRAIT_URL"],
        ))

    if os.getenv("WAV2LIP_URL"):
        reg.register("wav2lip", Wav2LipEngine(
            api_url=os.environ["WAV2LIP_URL"],
        ))

    return reg


# ═══════════════════════════════════════════════════════════════════════════
# 3. Application Factory
# ═══════════════════════════════════════════════════════════════════════════

def create_app(
    host: str = "0.0.0.0",
    port: int = 5000,
    debug: bool = False,
) -> FlaskMCPApp:
    """
    Build and wire the full FlaskMCP platform.

    This is an **application factory** — call it from tests, WSGI servers,
    or the ``if __name__`` block below.
    """

    # ── Core config ──────────────────────────────────────────────────
    mcp_config = MCPConfig(
        llm=CoreLLMConfig(
            provider=os.getenv("LLM_PROVIDER", "openai"),
            model=os.getenv("LLM_MODEL", "gpt-4o"),
            api_key=os.getenv("OPENAI_API_KEY", ""),
            base_url=os.getenv("LLM_BASE_URL", ""),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
        ),
        agent=AgentConfig(
            enabled=True,
            system_prompt=os.getenv("AGENT_SYSTEM_PROMPT", (
                "You are FlaskMCP, an AI capability platform assistant.\n"
                "Available capabilities: TTS, LLM, Video, Dify, DigitalHuman, API Hub.\n"
                "Use the tools at your disposal to help the user."
            )),
            memory_enabled=True,
        ),
    )

    app = FlaskMCPApp(
        name=os.getenv("APP_NAME", "FlaskMCP"),
        config=mcp_config,
    )

    # ── Engine registries ────────────────────────────────────────────
    llm_reg = build_llm_registry()
    video_reg = build_video_registry()

    # ── Plugin registration (order matters: Hub must be last) ────────

    # 1 · TTS — voice synthesis
    tts_engine_name = os.getenv("TTS_ENGINE", "edge-tts")
    tts_engine = EdgeTTSEngine()  # default; extend for CosyVoice / GPT-SoVITS
    app.plugin_manager.register(TTSPlugin(
        config=TTSConfig(
            audio_dir=os.getenv("TTS_AUDIO_DIR", "static/audio"),
            default_voice=os.getenv("TTS_VOICE", "zh-CN-XiaoxiaoNeural"),
            default_speed=float(os.getenv("TTS_SPEED", "1.0")),
            max_text_length=int(os.getenv("TTS_MAX_LENGTH", "100000")),
        ),
        engine=tts_engine,
    ))

    # 2 · LLM — large language models
    if llm_reg.list_engines():
        app.plugin_manager.register(LLMPlugin(
            config=LLMConfig(
                max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
                temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
            ),
            engine_registry=llm_reg,
        ))
        logger.info(f"LLM engines: {[e['id'] for e in llm_reg.list_engines()]}")
    else:
        logger.warning("No LLM API keys found — LLM plugin disabled. Set DEEPSEEK_API_KEY or OPENAI_API_KEY.")

    # 3 · Video — talking-head generation
    if video_reg.list_engines():
        app.plugin_manager.register(VideoPlugin(
            config=VideoConfig(
                output_dir=os.getenv("VIDEO_OUTPUT_DIR", "static/videos"),
            ),
            engine_registry=video_reg,
        ))
        logger.info(f"Video engines: {[e['id'] for e in video_reg.list_engines()]}")
    else:
        logger.info("No video engine URLs found — Video plugin disabled. Set SADTALKER_URL etc.")

    # 4 · Dify — workflow orchestration backend
    if os.getenv("DIFY_API_KEY"):
        app.plugin_manager.register(DifyPlugin(config=DifyConfig(
            base_url=os.getenv("DIFY_BASE_URL", "http://localhost"),
            api_key=os.environ["DIFY_API_KEY"],
        )))
    else:
        logger.info("DIFY_API_KEY not set — Dify plugin disabled.")

    # 5 · Digital Human — avatar animation
    app.plugin_manager.register(DigitalHumanPlugin(config=DigitalHumanConfig(
        avatar_dir=os.getenv("DH_AVATAR_DIR", "static/avatars"),
        video_dir=os.getenv("DH_VIDEO_DIR", "static/videos"),
    )))

    # 6 · API Hub — unified connector & pipeline bus (always last)
    app.plugin_manager.register(ApiHubPlugin(config=ApiHubConfig()))

    # ── Routes ───────────────────────────────────────────────────────

    @app.flask_app.route("/")
    def index():
        return redirect("/admin")

    @app.flask_app.route("/audio/<path:filename>")
    def serve_audio(filename):
        audio_dir = os.path.abspath(os.getenv("TTS_AUDIO_DIR", "static/audio"))
        return send_from_directory(audio_dir, filename)

    return app


# ═══════════════════════════════════════════════════════════════════════════
# 4. CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

BANNER = r"""
  _____ _           _    __  __  ____ ____
 |  ___| | __ _ ___| | _|  \/  |/ ___|  _ \
 | |_  | |/ _` / __| |/ / |\/| | |   | |_) |
 |  _| | | (_| \__ \   <| |  | | |___|  __/
 |_|   |_|\__,_|___/_|\_\_|  |_|\____|_|

  AI Capability Platform — v{version}
  Plugins: TTS · LLM · Video · Dify · DigitalHuman · API Hub
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="FlaskMCP — Open-Source AI Capability Platform",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python main.py                        # start with defaults\n"
            "  python main.py -p 8000 --debug        # custom port + debug\n"
            "  python main.py --host 127.0.0.1       # local only\n"
        ),
    )
    parser.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"),
                        help="Bind host (default: 0.0.0.0)")
    parser.add_argument("-p", "--port", type=int,
                        default=int(os.getenv("PORT", "5000")),
                        help="Bind port (default: 5000)")
    parser.add_argument("-d", "--debug", action="store_true",
                        default=os.getenv("DEBUG", "").lower() in ("1", "true", "yes"),
                        help="Enable debug / hot-reload")
    return parser.parse_args()


def main():
    from flask_mcp import __version__
    args = parse_args()

    print(BANNER.format(version=__version__))

    app = create_app(host=args.host, port=args.port, debug=args.debug)

    logger.info("─" * 60)
    logger.info(f"  Dashboard   →  http://{args.host}:{args.port}/admin")
    logger.info(f"  MCP (SSE)   →  http://{args.host}:{args.port}/mcp/sse")
    logger.info(f"  MCP (HTTP)  →  POST http://{args.host}:{args.port}/mcp")
    logger.info("─" * 60)

    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
