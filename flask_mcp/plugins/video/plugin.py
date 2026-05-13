"""
VideoPlugin — FlaskMCP plugin for multi-engine video generation.

Engine-agnostic: SadTalker, MuseTalk, LivePortrait, Wav2Lip, or custom.

Registers:
  Tools:
    - video_generate       — 图片+音频生成说话视频
    - video_list_engines   — 列出已注册的视频引擎
    - video_switch_engine  — 切换默认引擎

  Resources:
    - video://engines      — 引擎列表
"""

from __future__ import annotations

import json
import os
import uuid
from typing import TYPE_CHECKING, Optional

from loguru import logger

from flask_mcp.plugins.base import PluginBase
from flask_mcp.plugins.video.config import VideoConfig
from flask_mcp.plugins.video.engines import VideoEngineRegistry

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


class VideoPlugin(PluginBase):
    name = "video"
    description = "Multi-engine video generation (SadTalker, MuseTalk, LivePortrait, Wav2Lip, etc.)"
    version = "1.0.0"
    author = "FlaskMCP"

    def __init__(self, config: Optional[VideoConfig] = None, engine_registry: Optional[VideoEngineRegistry] = None):
        self._config = config or VideoConfig()
        self._registry = engine_registry or VideoEngineRegistry()

    @property
    def registry(self) -> VideoEngineRegistry:
        return self._registry

    def setup(self, app: "FlaskMCPApp"):
        reg = self._registry
        cfg = self._config
        os.makedirs(cfg.output_dir, exist_ok=True)
        logger.info("Video Plugin: registering tools, resources …")

        @app.tool(name="video_generate", tags=["video", "talking_head"],
                   description="图片+音频生成说话视频。支持多引擎切换。")
        async def video_generate(
            image_path: str,
            audio_path: str,
            engine: str = "",
            output_name: str = "",
        ) -> dict:
            eng = reg.get(engine)
            if not output_name:
                output_name = f"video_{uuid.uuid4().hex[:10]}.mp4"
            output_path = os.path.join(cfg.output_dir, output_name)
            result = await eng.generate(image_path, audio_path, output_path)
            result["url"] = f"/admin/digital_human/videos/{output_name}"
            result["name"] = output_name
            return result

        @app.tool(name="video_list_engines", tags=["video"],
                   description="列出所有已注册的视频生成引擎。")
        def video_list_engines() -> list:
            return reg.list_engines()

        @app.tool(name="video_switch_engine", tags=["video"],
                   description="切换默认视频生成引擎。")
        def video_switch_engine(engine_name: str) -> dict:
            if engine_name not in [e["id"] for e in reg.list_engines()]:
                raise ValueError(f"Engine not found: {engine_name}")
            reg._default = engine_name
            return {"default_engine": engine_name}

        @app.resource("video://engines", name="video_engines", mime_type="application/json",
                       description="已注册的视频生成引擎列表", tags=["video"])
        def video_engines_resource() -> str:
            return json.dumps(reg.list_engines(), ensure_ascii=False)

        logger.info(f"Video Plugin registered: 3 tools, 1 resource, {len(reg.list_engines())} engines")

    def teardown(self, app: "FlaskMCPApp"):
        for name in ["video_generate", "video_list_engines", "video_switch_engine"]:
            app.tool_registry.remove(name)
