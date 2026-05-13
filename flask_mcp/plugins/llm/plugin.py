"""
LLMPlugin — FlaskMCP plugin for multi-model LLM capability.

Engine-agnostic: DeepSeek, OpenAI, Anthropic, Qwen, or any custom LLMEngine.

Registers:
  Tools:
    - llm_chat            — 与 LLM 对话
    - llm_list_engines    — 列出已注册的 LLM 引擎
    - llm_list_models     — 列出指定引擎的可用模型
    - llm_switch_engine   — 切换默认引擎

  Resources:
    - llm://engines       — 引擎列表

  Prompts:
    - llm_compare_models  — 多模型对比提示词
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Optional

from loguru import logger

from flask_mcp.plugins.base import PluginBase
from flask_mcp.plugins.llm.config import LLMConfig
from flask_mcp.plugins.llm.engines import LLMEngineRegistry

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


class LLMPlugin(PluginBase):
    name = "llm"
    description = "Multi-model LLM capability with pluggable engines (DeepSeek, OpenAI, Claude, Qwen, etc.)"
    version = "1.0.0"
    author = "FlaskMCP"

    def __init__(self, config: Optional[LLMConfig] = None, engine_registry: Optional[LLMEngineRegistry] = None):
        self._config = config or LLMConfig()
        self._registry = engine_registry or LLMEngineRegistry()
        self._conversations: dict[str, list] = {}

    @property
    def registry(self) -> LLMEngineRegistry:
        return self._registry

    def setup(self, app: "FlaskMCPApp"):
        reg = self._registry
        cfg = self._config
        convs = self._conversations
        logger.info("LLM Plugin: registering tools, resources, prompts …")

        @app.tool(name="llm_chat", tags=["llm", "chat"],
                   description="与 LLM 对话。支持多引擎切换、多轮会话、模型选择。")
        async def llm_chat(
            message: str,
            engine: str = "",
            model: str = "",
            session_id: str = "default",
            system_prompt: str = "",
            temperature: float = 0.7,
            max_tokens: int = 4096,
        ) -> dict:
            eng = reg.get(engine)
            # Build messages
            history = convs.setdefault(session_id, [])
            if system_prompt and (not history or history[0].get("role") != "system"):
                history.insert(0, {"role": "system", "content": system_prompt})
            history.append({"role": "user", "content": message})
            # Trim history
            if len(history) > cfg.history_limit:
                sys_msg = [history[0]] if history[0].get("role") == "system" else []
                history = sys_msg + history[-(cfg.history_limit - len(sys_msg)):]
                convs[session_id] = history

            result = await eng.chat(history, model=model, temperature=temperature, max_tokens=max_tokens)
            history.append({"role": "assistant", "content": result["content"]})
            return result

        @app.tool(name="llm_list_engines", tags=["llm"],
                   description="列出所有已注册的 LLM 引擎及其信息。")
        def llm_list_engines() -> list:
            return reg.list_engines()

        @app.tool(name="llm_list_models", tags=["llm"],
                   description="列出指定引擎的可用模型。")
        async def llm_list_models(engine: str = "") -> list:
            eng = reg.get(engine)
            return await eng.list_models()

        @app.tool(name="llm_switch_engine", tags=["llm"],
                   description="切换默认 LLM 引擎。")
        def llm_switch_engine(engine_name: str) -> dict:
            if engine_name not in [e["id"] for e in reg.list_engines()]:
                raise ValueError(f"Engine not found: {engine_name}")
            reg._default = engine_name
            return {"default_engine": engine_name}

        @app.resource("llm://engines", name="llm_engines", mime_type="application/json",
                       description="已注册的 LLM 引擎列表", tags=["llm"])
        def llm_engines_resource() -> str:
            return json.dumps(reg.list_engines(), ensure_ascii=False)

        @app.prompt(name="llm_compare_models", tags=["llm"],
                     description="多模型对比：用同一问题测试不同 LLM 的回答质量。")
        def llm_compare_models(question: str, models: str = "") -> str:
            return (
                f"请用以下问题分别测试不同的 LLM 模型，对比回答质量。\n\n"
                f"## 问题\n{question}\n\n"
                f"{'## 指定模型: ' + models if models else '## 请调用 llm_list_engines 查看可用引擎'}\n\n"
                f"对每个模型的回答，请从以下维度评分(1-10):\n"
                f"- 准确性\n- 完整性\n- 逻辑性\n- 创造性\n- 响应速度\n\n"
                f"最后给出综合排名和推荐。\n"
            )

        logger.info(f"LLM Plugin registered: 4 tools, 1 resource, 1 prompt, {len(reg.list_engines())} engines")

    def teardown(self, app: "FlaskMCPApp"):
        for name in ["llm_chat", "llm_list_engines", "llm_list_models", "llm_switch_engine"]:
            app.tool_registry.remove(name)
