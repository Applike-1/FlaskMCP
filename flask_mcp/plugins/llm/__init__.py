"""
FlaskMCP LLM Plugin — multi-model large language model capability.

Engine-agnostic: register any number of LLM backends (DeepSeek, OpenAI,
Anthropic Claude, Qwen, etc.) and switch between them at runtime.

Usage:
    from flask_mcp.plugins.llm import LLMPlugin, LLMConfig
    from flask_mcp.plugins.llm.engines import (
        LLMEngineRegistry, DeepSeekEngine, OpenAIEngine,
    )

    reg = LLMEngineRegistry()
    reg.register("deepseek", DeepSeekEngine(api_key="sk-xxx"), default=True)
    reg.register("openai", OpenAIEngine(api_key="sk-xxx"))

    app.plugin_manager.register(LLMPlugin(engine_registry=reg))
"""

from flask_mcp.plugins.llm.plugin import LLMPlugin
from flask_mcp.plugins.llm.config import LLMConfig
from flask_mcp.plugins.llm.engines import (
    LLMEngine,
    LLMEngineRegistry,
    DeepSeekEngine,
    OpenAIEngine,
    AnthropicEngine,
    QwenEngine,
)

__all__ = [
    "LLMPlugin", "LLMConfig",
    "LLMEngine", "LLMEngineRegistry",
    "DeepSeekEngine", "OpenAIEngine", "AnthropicEngine", "QwenEngine",
]
