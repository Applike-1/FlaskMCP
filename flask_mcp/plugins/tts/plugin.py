"""
TTSPlugin — FlaskMCP plugin that exposes TTS as MCP tools, resources, and prompts.

Registers:
  Tools:
    - tts_generate_audio       — 文本转语音
    - tts_list_voices          — 列出可用声音
    - tts_book_synthesis       — 书籍角色配音合成
    - tts_configure_book       — 配置书籍角色
    - tts_get_book_roles       — 获取书籍角色列表
    - tts_create_timeline      — 创建音频文字时间轴
    - tts_audio_to_text_pos    — 音频位置→文字位置
    - tts_text_to_audio_pos    — 文字位置→音频位置
    - tts_delete_audio         — 删除音频文件

  Resources:
    - tts://voices/{language}  — 获取指定语言的声音列表
    - tts://book/{book_id}     — 获取书籍角色配置
    - tts://timeline/{key}     — 获取时间轴数据

  Prompts:
    - tts_audiobook_script     — 生成有声书脚本提示词
    - tts_voice_selection      — 声音选择建议提示词
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import TYPE_CHECKING, Any, Optional

from loguru import logger

from flask_mcp.plugins.base import PluginBase
from flask_mcp.plugins.tts.config import (
    BookConfig,
    BookRoleConfig,
    TTSConfig,
    VoiceActorConfig,
)
from flask_mcp.plugins.tts.service import TTSService, TTSEngine

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


class TTSPlugin(PluginBase):
    """
    Text-to-Speech plugin for FlaskMCP.

    Wraps a pluggable TTS engine (user-provided) as standard MCP
    tools / resources / prompts.  No vendor-specific engine is bundled.
    """

    name = "tts"
    description = "Text-to-Speech capability with pluggable engine, book role synthesis and timeline"
    version = "1.0.0"
    author = "FlaskMCP"

    def __init__(self, config: Optional[TTSConfig] = None, engine=None):
        self._config = config or TTSConfig()
        self._engine = engine  # Optional TTSEngine instance
        self._service: Optional[TTSService] = None

    @property
    def service(self) -> TTSService:
        if self._service is None:
            self._service = TTSService(self._config, engine=self._engine)
        return self._service

    # ==================================================================
    # Plugin lifecycle
    # ==================================================================

    def setup(self, app: "FlaskMCPApp"):
        """Register all TTS tools, resources, and prompts."""
        svc = self.service
        logger.info("TTS Plugin: registering tools, resources, prompts …")

        # ---- Tools ---------------------------------------------------

        @app.tool(name="tts_generate_audio", tags=["tts", "audio"], description="将文本转换为语音音频文件。支持多种声音和语速调节。")
        async def tts_generate_audio(
            text: str,
            voice_id: str = "",
            speed: float = 1.0,
            user_id: str = "anonymous",
            file_name: str = "",
            file_path: str = "",
        ) -> dict:
            """将文本转换为语音音频文件。支持多种声音和语速调节。"""
            return await svc.generate_audio(
                text=text,
                voice_id=voice_id,
                speed=speed,
                user_id=user_id,
                file_name=file_name or None,
                file_path=file_path or None,
            )

        @app.tool(name="tts_list_voices", tags=["tts", "voice"], description="列出可用的 TTS 声音，支持按语言和性别过滤。")
        async def tts_list_voices(
            language: str = "zh-CN",
            gender: str = "",
        ) -> list:
            """列出可用的 TTS 声音，支持按语言和性别过滤。"""
            return await svc.list_voices(
                language=language,
                gender=gender or None,
            )

        @app.tool(name="tts_book_synthesis", tags=["tts", "book"], description="书籍角色配音合成。根据角色配置自动选择对应配音员生成语音。")
        async def tts_book_synthesis(
            book_id: str,
            text: str,
            role_id: str = "",
            version: str = "vip",
        ) -> dict:
            """书籍角色配音合成。根据角色配置自动选择对应配音员生成语音。"""
            return await svc.book_synthesis(
                book_id=book_id,
                text=text,
                role_id=role_id or None,
                version=version,
            )

        @app.tool(name="tts_configure_book", tags=["tts", "book"], description="配置书籍的角色和配音方案（VIP/SVIP）。")
        def tts_configure_book(
            book_id: str,
            version: str = "VIP",
            roles_json: str = "[]",
            voice_settings_json: str = "{}",
        ) -> dict:
            """配置书籍的角色和配音方案（VIP/SVIP）。roles_json 为 JSON 数组。"""
            roles_raw = json.loads(roles_json)
            voice_settings = json.loads(voice_settings_json)
            roles: dict[str, BookRoleConfig] = {}
            for r in roles_raw:
                vip = None
                svip = None
                if r.get("vip_voice_actor"):
                    vip = VoiceActorConfig(**r["vip_voice_actor"])
                if r.get("svip_voice_actor"):
                    svip = VoiceActorConfig(**r["svip_voice_actor"])
                rc = BookRoleConfig(
                    role_id=r["role_id"],
                    role_name=r["role_name"],
                    role_type=r.get("role_type", 2),
                    vip_voice_actor=vip,
                    svip_voice_actor=svip,
                )
                roles[rc.role_id] = rc

            cfg = BookConfig(version=version, roles=roles, voice_settings=voice_settings)
            svc.configure_book(book_id, cfg)
            return {"success": True, "book_id": book_id, "roles_count": len(roles)}

        @app.tool(name="tts_get_book_roles", tags=["tts", "book"], description="获取书籍的角色配置列表。")
        def tts_get_book_roles(book_id: str) -> dict:
            """获取书籍的角色配置列表。"""
            return svc.get_book_roles(book_id)

        @app.tool(name="tts_create_timeline", tags=["tts", "timeline"], description="创建音频与文字的时间轴映射。")
        def tts_create_timeline(
            book_id: str,
            text_content: str,
            audio_url: str,
            chapter_id: str = "",
        ) -> dict:
            """创建音频与文字的时间轴映射。"""
            return svc.create_timeline(
                book_id=book_id,
                text_content=text_content,
                audio_url=audio_url,
                chapter_id=chapter_id or None,
            )

        @app.tool(name="tts_audio_to_text_pos", tags=["tts", "timeline"], description="根据音频播放秒数定位对应的文字段落。")
        def tts_audio_to_text_pos(
            book_id: str,
            audio_url: str,
            position_seconds: float,
        ) -> dict:
            """根据音频播放秒数定位对应的文字段落。"""
            return svc.audio_position_to_text(book_id, audio_url, position_seconds)

        @app.tool(name="tts_text_to_audio_pos", tags=["tts", "timeline"], description="根据文字字符位置定位对应的音频时间。")
        def tts_text_to_audio_pos(
            book_id: str,
            text_content: str,
            text_position: int,
        ) -> dict:
            """根据文字字符位置定位对应的音频时间。"""
            return svc.text_position_to_audio(book_id, text_content, text_position)

        @app.tool(name="tts_delete_audio", tags=["tts", "audio"], description="删除一个已生成的音频文件。")
        def tts_delete_audio(audio_id: str) -> dict:
            """删除一个已生成的音频文件。"""
            path = os.path.join(svc.config.audio_dir, audio_id)
            if os.path.exists(path):
                os.remove(path)
                srt = path + ".srt"
                if os.path.exists(srt):
                    os.remove(srt)
                return {"success": True, "deleted": audio_id}
            return {"success": False, "error": f"文件不存在: {audio_id}"}

        # ---- Resources -----------------------------------------------

        @app.resource("tts://voices/{language}", name="tts_voices", mime_type="application/json",
                       description="获取指定语言的可用声音列表", tags=["tts"])
        async def tts_voices_resource(language: str) -> str:
            voices = await svc.list_voices(language=language)
            return json.dumps(voices, ensure_ascii=False)

        @app.resource("tts://config", name="tts_config", mime_type="application/json",
                       description="获取当前 TTS 引擎配置信息", tags=["tts"])
        def tts_config_resource() -> str:
            return json.dumps({
                "default_voice": svc.config.default_voice,
                "default_speed": svc.config.default_speed,
                "audio_dir": svc.config.audio_dir,
                "max_text_length": svc.config.max_text_length,
            }, ensure_ascii=False)

        @app.resource("tts://audio_files", name="tts_audio_files", mime_type="application/json",
                       description="获取已生成的音频文件列表", tags=["tts"])
        def tts_audio_files_resource() -> str:
            files = []
            if os.path.isdir(svc.config.audio_dir):
                for fname in os.listdir(svc.config.audio_dir):
                    if fname.endswith((".mp3", ".wav")):
                        fpath = os.path.join(svc.config.audio_dir, fname)
                        files.append({
                            "name": fname,
                            "size_kb": round(os.path.getsize(fpath) / 1024, 1),
                        })
            return json.dumps(files, ensure_ascii=False)

        # ---- Prompts -------------------------------------------------

        @app.prompt(name="resume_screening", tags=["resume", "ai"],
                     description="AI 简历筛选：根据岗位要求从简历中提取关键信息并评分。")
        def resume_screening(resume_text: str, job_requirements: str = "Python开发工程师，3年以上经验") -> str:
            """AI 简历筛选提示词。"""
            return (
                f"你是一个资深 HR 和技术面试官。请根据岗位要求对以下简历进行智能筛选和评估。\n\n"
                f"## 岗位要求\n{job_requirements}\n\n"
                f"## 简历内容\n{resume_text}\n\n"
                f"## 请输出以下内容\n"
                f"1. **匹配度评分** (0-100分)\n"
                f"2. **关键信息提取**\n"
                f"   - 姓名、联系方式\n"
                f"   - 学历、毕业院校\n"
                f"   - 工作年限、当前公司\n"
                f"   - 核心技术栈\n"
                f"   - 项目亮点 (最多3个)\n"
                f"3. **优势分析** (与岗位匹配的亮点)\n"
                f"4. **不足/风险** (与岗位不匹配的地方)\n"
                f"5. **面试建议** (推荐追问的问题)\n"
                f"6. **结论**: 推荐面试 / 待定 / 不推荐\n\n"
                f"请用结构化的 JSON 格式输出。\n"
            )

        @app.prompt(name="resume_batch_rank", tags=["resume", "ai"],
                     description="批量简历排名：对多份简历按岗位匹配度排序。")
        def resume_batch_rank(resumes_json: str, job_requirements: str = "Python开发工程师") -> str:
            """批量简历排名提示词。"""
            return (
                f"你是一个 AI 招聘助手。请对以下多份简历按照与岗位的匹配度进行排名。\n\n"
                f"## 岗位要求\n{job_requirements}\n\n"
                f"## 简历列表 (JSON)\n{resumes_json}\n\n"
                f"## 请输出\n"
                f"按匹配度从高到低排序，每人一行:\n"
                f"排名 | 姓名 | 匹配度 | 核心优势 | 主要不足 | 建议\n\n"
                f"最后给出 Top 3 推荐面试名单和理由。\n"
            )

        logger.info(
            f"TTS Plugin registered: "
            f"{len([t for t in app.tool_registry.list_tools() if 'tts' in t.tags])} tools, "
            f"3 resources, 2 prompts"
        )

    def teardown(self, app: "FlaskMCPApp"):
        """Cleanup on plugin unload."""
        tool_names = [
            "tts_generate_audio", "tts_list_voices", "tts_book_synthesis",
            "tts_configure_book", "tts_get_book_roles", "tts_create_timeline",
            "tts_audio_to_text_pos", "tts_text_to_audio_pos", "tts_delete_audio",
        ]
        for name in tool_names:
            app.tool_registry.remove(name)
        logger.info("TTS Plugin unloaded")
