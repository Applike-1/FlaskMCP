"""Tests for the TTS plugin integration."""

import json
import os
import pytest

from flask_mcp.core.app import FlaskMCPApp
from flask_mcp.plugins.tts.config import (
    TTSConfig,
    BookConfig,
    BookRoleConfig,
    VoiceActorConfig,
)
from flask_mcp.plugins.tts.service import TTSService
from flask_mcp.plugins.tts.plugin import TTSPlugin


class TestTTSConfig:

    def test_default_config(self):
        cfg = TTSConfig()
        assert cfg.audio_dir == "static/audio"
        assert cfg.default_voice == "default"
        assert cfg.default_speed == 1.0
        assert cfg.oss.enabled is False

    def test_oss_domain(self):
        from flask_mcp.plugins.tts.config import OSSConfig
        oss = OSSConfig(bucket_name="mybucket", endpoint="oss-cn-hangzhou.aliyuncs.com")
        assert oss.get_domain() == "https://mybucket.oss-cn-hangzhou.aliyuncs.com"

    def test_oss_custom_domain(self):
        from flask_mcp.plugins.tts.config import OSSConfig
        oss = OSSConfig(domain="https://cdn.example.com")
        assert oss.get_domain() == "https://cdn.example.com"


class TestTTSService:

    def setup_method(self):
        self.config = TTSConfig(audio_dir="test_audio_output")
        self.service = TTSService(self.config)

    def teardown_method(self):
        import shutil
        if os.path.exists("test_audio_output"):
            shutil.rmtree("test_audio_output")

    def test_default_book_config(self):
        cfg = self.service.get_book_config("nonexistent-book")
        assert cfg.version == "VIP"
        assert "narrator" in cfg.roles
        assert "male_lead" in cfg.roles
        assert "female_lead" in cfg.roles

    def test_configure_book(self):
        book_cfg = BookConfig(
            version="SVIP",
            roles={
                "hero": BookRoleConfig(
                    role_id="hero",
                    role_name="英雄",
                    role_type=0,
                    vip_voice_actor=VoiceActorConfig(
                        voice_actor_id="my-engine-male-1",
                        voice_actor_name="男声1",
                        gender=1,
                    ),
                ),
            },
        )
        self.service.configure_book("test-book", book_cfg)
        fetched = self.service.get_book_config("test-book")
        assert fetched.version == "SVIP"
        assert "hero" in fetched.roles
        assert fetched.roles["hero"].vip_voice_actor.voice_actor_id == "my-engine-male-1"

    def test_get_book_roles(self):
        result = self.service.get_book_roles("any-book")
        assert "roles" in result
        assert len(result["roles"]) == 3  # default narrator, male_lead, female_lead

    def test_timeline_creation(self):
        text = "你好世界。这是一个测试。FlaskMCP框架很棒！"
        result = self.service.create_timeline(
            book_id="book1",
            text_content=text,
            audio_url="/static/audio/test.mp3",
        )
        assert result["segments_count"] == 3

    def test_audio_position_to_text(self):
        text = "第一句话。第二句话。第三句话。"
        self.service.create_timeline("book2", text, "/audio.mp3")
        result = self.service.audio_position_to_text("book2", "/audio.mp3", 0.5)
        assert result["success"] is True
        assert "text" in result

    def test_text_position_to_audio(self):
        text = "第一句话。第二句话。第三句话。"
        self.service.create_timeline("book3", text, "/audio.mp3")
        result = self.service.text_position_to_audio("book3", text, 6)
        assert result["success"] is True
        assert "audio_position" in result

    def test_timeline_not_found(self):
        result = self.service.audio_position_to_text("missing", "/nope.mp3", 0)
        assert result["success"] is False

    def test_resolve_voice_narrator_fallback(self):
        cfg = self.service._default_book_config()
        vid, vname = self.service._resolve_voice(cfg, None, "vip")
        assert vid == "default-female"

    def test_resolve_voice_svip(self):
        cfg = self.service._default_book_config()
        vid, vname = self.service._resolve_voice(cfg, "male_lead", "svip")
        assert vid == "premium-male"
        assert "高级男声" in vname

    def test_split_sentences(self):
        segs = self.service._split_sentences("你好。世界！测试？")
        assert len(segs) == 3

    def test_estimate_timeline(self):
        segs = [
            {"index": 0, "text": "你好", "text_start": 0, "text_length": 2, "text_end": 2},
            {"index": 1, "text": "世界", "text_start": 3, "text_length": 2, "text_end": 5},
        ]
        tl = self.service._estimate_timeline(segs)
        assert len(tl) == 2
        assert tl[0]["time_start"] == 0.0
        assert tl[1]["time_start"] > 0


class TestTTSPluginRegistration:

    def test_plugin_registers_tools(self):
        app = FlaskMCPApp("TTS-Test")
        plugin = TTSPlugin()
        app.plugin_manager.register(plugin)

        tool_names = [t.name for t in app.tool_registry.list_tools()]
        assert "tts_generate_audio" in tool_names
        assert "tts_list_voices" in tool_names
        assert "tts_book_synthesis" in tool_names
        assert "tts_configure_book" in tool_names
        assert "tts_get_book_roles" in tool_names
        assert "tts_create_timeline" in tool_names
        assert "tts_audio_to_text_pos" in tool_names
        assert "tts_text_to_audio_pos" in tool_names
        assert "tts_delete_audio" in tool_names

    def test_plugin_registers_resources(self):
        app = FlaskMCPApp("TTS-Test")
        plugin = TTSPlugin()
        app.plugin_manager.register(plugin)

        resource_uris = [r.uri for r in app.resource_registry.list_resources()]
        assert "tts://voices/{language}" in resource_uris
        assert "tts://book/{book_id}" in resource_uris
        assert "tts://timeline/{book_id}" in resource_uris

    def test_plugin_registers_prompts(self):
        app = FlaskMCPApp("TTS-Test")
        plugin = TTSPlugin()
        app.plugin_manager.register(plugin)

        prompt_names = [p.name for p in app.prompt_registry.list_prompts()]
        assert "tts_audiobook_script" in prompt_names
        assert "tts_voice_selection" in prompt_names

    def test_plugin_info(self):
        plugin = TTSPlugin()
        info = plugin.get_info()
        assert info["name"] == "tts"
        assert info["version"] == "1.0.0"

    def test_plugin_teardown_removes_tools(self):
        app = FlaskMCPApp("TTS-Test")
        plugin = TTSPlugin()
        app.plugin_manager.register(plugin)
        assert app.tool_registry.get("tts_generate_audio") is not None

        app.plugin_manager.unregister("tts")
        assert app.tool_registry.get("tts_generate_audio") is None


class TestTTSToolsMCPProtocol:
    """Test TTS tools are callable via MCP protocol endpoints."""

    def setup_method(self):
        self.app = FlaskMCPApp("TTS-MCP-Test")
        self.app.plugin_manager.register(TTSPlugin())
        self.client = self.app.flask_app.test_client()

    def test_mcp_tools_list_includes_tts(self):
        resp = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "tools/list", "params": {}, "id": "1"},
            content_type="application/json",
        )
        assert resp.status_code == 200
        data = json.loads(resp.data)
        tool_names = [t["name"] for t in data["result"]["tools"]]
        assert "tts_generate_audio" in tool_names
        assert "tts_list_voices" in tool_names
        assert "tts_book_synthesis" in tool_names

    def test_api_tools_includes_tts(self):
        resp = self.client.get("/api/tools")
        assert resp.status_code == 200
        data = json.loads(resp.data)
        tool_names = [t["name"] for t in data]
        assert "tts_generate_audio" in tool_names

    def test_mcp_call_sync_tool(self):
        """Test calling tts_get_book_roles (sync) via MCP."""
        resp = self.client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "method": "tools/call",
                "params": {
                    "name": "tts_get_book_roles",
                    "arguments": {"book_id": "test-book"},
                },
                "id": "2",
            },
            content_type="application/json",
        )
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert data["result"]["isError"] is False
        # Content should be JSON string containing roles
        content_text = data["result"]["content"][0]["text"]
        parsed = json.loads(content_text)
        assert "roles" in parsed

    def test_mcp_call_timeline_tool(self):
        """Test creating a timeline via MCP tools/call."""
        resp = self.client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "method": "tools/call",
                "params": {
                    "name": "tts_create_timeline",
                    "arguments": {
                        "book_id": "demo",
                        "text_content": "你好世界。这是测试。",
                        "audio_url": "/audio/demo.mp3",
                    },
                },
                "id": "3",
            },
            content_type="application/json",
        )
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert data["result"]["isError"] is False

    def test_health_includes_tts_tools(self):
        resp = self.client.get("/api/health")
        data = json.loads(resp.data)
        assert data["tools"] >= 9  # at least 9 TTS tools registered


class TestEdgeTTSEngine:
    """Tests for the EdgeTTSEngine concrete implementation."""

    def test_import(self):
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        engine = EdgeTTSEngine()
        assert engine.rate == "+0%"
        assert engine.volume == "+0%"
        assert engine.pitch == "+0Hz"
        assert engine.proxy is None

    def test_custom_params(self):
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        engine = EdgeTTSEngine(rate="-20%", volume="+10%", pitch="-5Hz", proxy="http://proxy:8080")
        assert engine.rate == "-20%"
        assert engine.volume == "+10%"
        assert engine.pitch == "-5Hz"
        assert engine.proxy == "http://proxy:8080"

    def test_speed_to_rate_normal(self):
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        engine = EdgeTTSEngine(rate="+0%")
        assert engine._speed_to_rate(1.0) == "+0%"

    def test_speed_to_rate_fast(self):
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        engine = EdgeTTSEngine()
        assert engine._speed_to_rate(1.5) == "+50%"

    def test_speed_to_rate_slow(self):
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        engine = EdgeTTSEngine()
        assert engine._speed_to_rate(0.8) == "-20%"

    def test_is_tts_engine_subclass(self):
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        from flask_mcp.plugins.tts.service import TTSEngine
        assert issubclass(EdgeTTSEngine, TTSEngine)

    def test_plugin_with_edge_engine(self):
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        engine = EdgeTTSEngine()
        config = TTSConfig(default_voice="zh-CN-XiaoxiaoNeural")
        plugin = TTSPlugin(config=config, engine=engine)
        assert plugin._engine is engine
        assert plugin.service.engine is engine
        assert plugin.service.config.default_voice == "zh-CN-XiaoxiaoNeural"

    @pytest.mark.asyncio
    async def test_list_voices(self):
        """Integration test: actually calls Microsoft Edge TTS service."""
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        engine = EdgeTTSEngine()
        voices = await engine.list_voices(language="zh-CN")
        assert len(voices) > 0
        assert all("id" in v and "name" in v and "gender" in v for v in voices)
        # Verify well-known Chinese voice exists
        ids = [v["id"] for v in voices]
        assert "zh-CN-XiaoxiaoNeural" in ids

    @pytest.mark.asyncio
    async def test_synthesize(self, tmp_path):
        """Integration test: actually generates audio via Edge TTS."""
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        engine = EdgeTTSEngine()
        output = str(tmp_path / "test_output.mp3")
        await engine.synthesize(
            text="你好，这是集成测试。",
            voice_id="zh-CN-XiaoxiaoNeural",
            speed=1.0,
            output_path=output,
        )
        assert os.path.exists(output)
        assert os.path.getsize(output) > 0

    @pytest.mark.asyncio
    async def test_synthesize_with_speed(self, tmp_path):
        """Integration test: generates audio with speed adjustment."""
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine
        engine = EdgeTTSEngine()
        output = str(tmp_path / "test_fast.mp3")
        await engine.synthesize(
            text="快速语音测试。",
            voice_id="zh-CN-XiaoxiaoNeural",
            speed=1.5,
            output_path=output,
        )
        assert os.path.exists(output)
        assert os.path.getsize(output) > 0
