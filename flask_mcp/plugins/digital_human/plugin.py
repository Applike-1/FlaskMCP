"""
DigitalHumanPlugin — FlaskMCP plugin for image-driven talking-head avatar.

Registers:
  Tools:
    - dh_list_avatars        — 列出可用的数字人形象
    - dh_set_default_avatar  — 设置默认形象
    - dh_get_avatar          — 获取当前数字人状态
    - dh_generate_talking    — 驱动数字人说话 (图片+音频→动画/视频)
    - dh_delete_avatar       — 删除形象

  Resources:
    - dh://avatars            — 形象列表
    - dh://status             — 数字人当前状态

  Prompts:
    - dh_persona_designer     — 设计数字人人设
"""

from __future__ import annotations

import base64
import json
import os
from typing import TYPE_CHECKING, Optional

from loguru import logger

from flask_mcp.plugins.base import PluginBase
from flask_mcp.plugins.digital_human.config import DigitalHumanConfig
from flask_mcp.plugins.digital_human.service import DigitalHumanService

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


class DigitalHumanPlugin(PluginBase):
    """
    Digital Human plugin for FlaskMCP.

    Provides image-driven talking-head avatar capability.
    Builtin mode: browser-side CSS/JS animation (zero dependency).
    Backend mode: proxy to SadTalker / MuseTalk / LivePortrait.
    """

    name = "digital_human"
    description = "Image-driven talking-head digital human with pluggable backends"
    version = "1.0.0"
    author = "FlaskMCP"

    def __init__(self, config: Optional[DigitalHumanConfig] = None):
        self._config = config or DigitalHumanConfig()
        self._service: Optional[DigitalHumanService] = None

    @property
    def service(self) -> DigitalHumanService:
        if self._service is None:
            self._service = DigitalHumanService(self._config)
        return self._service

    def setup(self, app: "FlaskMCPApp"):
        svc = self.service
        cfg = self._config
        logger.info("Digital Human Plugin: registering tools, resources, prompts …")

        # ---- Tools ---------------------------------------------------

        @app.tool(
            name="dh_list_avatars",
            tags=["digital_human", "avatar"],
            description="列出所有可用的数字人形象图片。",
        )
        def dh_list_avatars() -> list:
            return svc.list_avatars()

        @app.tool(
            name="dh_set_default_avatar",
            tags=["digital_human", "avatar"],
            description="设置默认数字人形象。",
        )
        def dh_set_default_avatar(avatar_id: str) -> dict:
            return svc.set_default_avatar(avatar_id)

        @app.tool(
            name="dh_get_avatar",
            tags=["digital_human"],
            description="获取当前数字人形象状态和配置。",
        )
        def dh_get_avatar() -> dict:
            return svc.get_default_avatar()

        @app.tool(
            name="dh_generate_talking",
            tags=["digital_human", "video"],
            description="驱动数字人说话：传入形象ID和音频路径，生成说话动画或视频。",
        )
        async def dh_generate_talking(
            avatar_id: str = "",
            audio_path: str = "",
            text: str = "",
        ) -> dict:
            """生成数字人说话动画/视频。"""
            aid = avatar_id or cfg.default_avatar
            if not aid:
                raise ValueError("请指定 avatar_id 或设置默认形象")
            return await svc.generate_talking_video(
                avatar_id=aid,
                audio_path=audio_path,
                text=text,
            )

        @app.tool(
            name="dh_delete_avatar",
            tags=["digital_human", "avatar"],
            description="删除一个数字人形象图片。",
        )
        def dh_delete_avatar(avatar_id: str) -> dict:
            ok = svc.delete_avatar(avatar_id)
            return {"success": ok, "deleted": avatar_id}

        # ---- Resources -----------------------------------------------

        @app.resource(
            "dh://avatars",
            name="dh_avatars",
            mime_type="application/json",
            description="获取所有数字人形象列表",
            tags=["digital_human"],
        )
        def dh_avatars_resource() -> str:
            return json.dumps(svc.list_avatars(), ensure_ascii=False)

        @app.resource(
            "dh://status",
            name="dh_status",
            mime_type="application/json",
            description="获取数字人当前状态",
            tags=["digital_human"],
        )
        def dh_status_resource() -> str:
            return json.dumps(svc.get_default_avatar(), ensure_ascii=False)

        # ---- Prompts -------------------------------------------------

        @app.prompt(
            name="dh_persona_designer",
            tags=["digital_human"],
            description="帮助设计数字人的人设、性格和说话风格。",
        )
        def dh_persona_designer(role_name: str, scenario: str = "通用助手") -> str:
            return (
                f"你是一个数字人形象设计师。请为数字人设计完整的人设。\n\n"
                f"角色名称: {role_name}\n"
                f"使用场景: {scenario}\n\n"
                f"请输出:\n"
                f"1. 人物性格描述（50字内）\n"
                f"2. 说话风格（语气、用词偏好）\n"
                f"3. 推荐的 TTS 声音（调用 tts_list_voices 查看可用声音）\n"
                f"4. 适合的形象描述（用于选择或生成头像图片）\n"
            )

        # ---- Flask routes for file serving ---

        from flask import send_from_directory, request, jsonify

        @app.flask_app.route("/admin/digital_human/avatars/<path:filename>")
        def dh_serve_avatar(filename):
            return send_from_directory(os.path.abspath(cfg.avatar_dir), filename)

        @app.flask_app.route("/admin/digital_human/videos/<path:filename>")
        def dh_serve_video(filename):
            return send_from_directory(os.path.abspath(cfg.video_dir), filename)

        @app.flask_app.route("/admin/digital_human/upload", methods=["POST"])
        def dh_upload_avatar():
            """Upload avatar image from the admin UI."""
            if "file" not in request.files:
                return jsonify({"error": "no file"}), 400
            f = request.files["file"]
            if not f.filename:
                return jsonify({"error": "empty filename"}), 400
            result = svc.save_avatar(f.filename, f.read())
            return jsonify(result)

        logger.info(
            f"Digital Human Plugin registered: "
            f"{len([t for t in app.tool_registry.list_tools() if 'digital_human' in t.tags])} tools, "
            f"2 resources, 1 prompt"
        )

    def teardown(self, app: "FlaskMCPApp"):
        tool_names = [
            "dh_list_avatars", "dh_set_default_avatar", "dh_get_avatar",
            "dh_generate_talking", "dh_delete_avatar",
        ]
        for name in tool_names:
            app.tool_registry.remove(name)
        logger.info("Digital Human Plugin unloaded")
