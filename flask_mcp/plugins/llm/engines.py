"""
LLM Engines — abstract interface + built-in implementations.

Architecture:
  LLMEngine (abstract)
    ├── DeepSeekEngine
    ├── OpenAIEngine
    ├── AnthropicEngine
    ├── QwenEngine
    └── CustomEngine (user-provided)

All engines share the same interface: chat() and list_models().
Users can register multiple engines and switch between them at runtime.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

import httpx
from loguru import logger


class LLMEngine(ABC):
    """Abstract interface for any LLM backend."""

    @abstractmethod
    async def chat(
        self,
        messages: list[dict],
        model: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> dict[str, Any]:
        """
        Send messages and get a response.

        Returns:
            {"content": str, "model": str, "usage": {"prompt_tokens": int, "completion_tokens": int}}
        """
        ...

    @abstractmethod
    async def list_models(self) -> list[dict[str, Any]]:
        """
        List available models.

        Returns:
            [{"id": str, "name": str, "description": str}, ...]
        """
        ...

    def get_info(self) -> dict[str, Any]:
        """Engine metadata (override to add details)."""
        return {"engine": self.__class__.__name__}


# =====================================================================
# DeepSeek
# =====================================================================

class DeepSeekEngine(LLMEngine):
    """DeepSeek API (compatible with OpenAI format)."""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.deepseek.com",
        default_model: str = "deepseek-chat",
        timeout: int = 120,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.timeout = timeout

    async def chat(self, messages, model="", temperature=0.7, max_tokens=4096):
        model = model or self.default_model
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens},
            )
            resp.raise_for_status()
            data = resp.json()
        choice = data["choices"][0]
        return {
            "content": choice["message"]["content"],
            "model": data.get("model", model),
            "usage": data.get("usage", {}),
        }

    async def list_models(self):
        return [
            {"id": "deepseek-chat", "name": "DeepSeek Chat", "description": "通用对话模型"},
            {"id": "deepseek-coder", "name": "DeepSeek Coder", "description": "代码生成模型"},
            {"id": "deepseek-reasoner", "name": "DeepSeek Reasoner", "description": "推理模型 (R1)"},
        ]

    def get_info(self):
        return {"engine": "DeepSeek", "base_url": self.base_url, "default_model": self.default_model}


# =====================================================================
# OpenAI
# =====================================================================

class OpenAIEngine(LLMEngine):
    """OpenAI API."""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.openai.com",
        default_model: str = "gpt-4o",
        timeout: int = 120,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.timeout = timeout

    async def chat(self, messages, model="", temperature=0.7, max_tokens=4096):
        model = model or self.default_model
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens},
            )
            resp.raise_for_status()
            data = resp.json()
        choice = data["choices"][0]
        return {
            "content": choice["message"]["content"],
            "model": data.get("model", model),
            "usage": data.get("usage", {}),
        }

    async def list_models(self):
        return [
            {"id": "gpt-4o", "name": "GPT-4o", "description": "多模态旗舰模型"},
            {"id": "gpt-4o-mini", "name": "GPT-4o Mini", "description": "高性价比模型"},
            {"id": "gpt-3.5-turbo", "name": "GPT-3.5 Turbo", "description": "快速模型"},
        ]

    def get_info(self):
        return {"engine": "OpenAI", "base_url": self.base_url, "default_model": self.default_model}


# =====================================================================
# Anthropic (Claude)
# =====================================================================

class AnthropicEngine(LLMEngine):
    """Anthropic Claude API."""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.anthropic.com",
        default_model: str = "claude-sonnet-4-20250514",
        timeout: int = 120,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.timeout = timeout

    async def chat(self, messages, model="", temperature=0.7, max_tokens=4096):
        model = model or self.default_model
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/v1/messages",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature},
            )
            resp.raise_for_status()
            data = resp.json()
        content = data["content"][0]["text"] if data.get("content") else ""
        return {
            "content": content,
            "model": data.get("model", model),
            "usage": data.get("usage", {}),
        }

    async def list_models(self):
        return [
            {"id": "claude-sonnet-4-20250514", "name": "Claude Sonnet 4", "description": "平衡性能与速度"},
            {"id": "claude-opus-4-20250514", "name": "Claude Opus 4", "description": "最强推理能力"},
            {"id": "claude-3-5-haiku-20241022", "name": "Claude 3.5 Haiku", "description": "快速经济"},
        ]

    def get_info(self):
        return {"engine": "Anthropic", "base_url": self.base_url, "default_model": self.default_model}


# =====================================================================
# Qwen (通义千问)
# =====================================================================

class QwenEngine(LLMEngine):
    """Alibaba Qwen API (DashScope, OpenAI-compatible)."""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://dashscope.aliyuncs.com/compatible-mode",
        default_model: str = "qwen-plus",
        timeout: int = 120,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.timeout = timeout

    async def chat(self, messages, model="", temperature=0.7, max_tokens=4096):
        model = model or self.default_model
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens},
            )
            resp.raise_for_status()
            data = resp.json()
        choice = data["choices"][0]
        return {
            "content": choice["message"]["content"],
            "model": data.get("model", model),
            "usage": data.get("usage", {}),
        }

    async def list_models(self):
        return [
            {"id": "qwen-plus", "name": "Qwen Plus", "description": "通义千问增强版"},
            {"id": "qwen-turbo", "name": "Qwen Turbo", "description": "通义千问快速版"},
            {"id": "qwen-max", "name": "Qwen Max", "description": "通义千问旗舰版"},
            {"id": "qwen-long", "name": "Qwen Long", "description": "长文本模型"},
        ]

    def get_info(self):
        return {"engine": "Qwen", "base_url": self.base_url, "default_model": self.default_model}


# =====================================================================
# Engine Registry
# =====================================================================

class LLMEngineRegistry:
    """
    Registry for multiple LLM engines.
    Allows switching between models at runtime.
    """

    def __init__(self):
        self._engines: dict[str, LLMEngine] = {}
        self._default: str = ""

    def register(self, name: str, engine: LLMEngine, default: bool = False):
        self._engines[name] = engine
        if default or not self._default:
            self._default = name
        logger.info(f"LLM engine registered: {name} ({engine.__class__.__name__})")

    def get(self, name: str = "") -> LLMEngine:
        name = name or self._default
        if name not in self._engines:
            raise ValueError(f"LLM engine not found: {name}. Available: {list(self._engines.keys())}")
        return self._engines[name]

    def list_engines(self) -> list[dict[str, Any]]:
        return [
            {"id": name, "is_default": name == self._default, **engine.get_info()}
            for name, engine in self._engines.items()
        ]

    @property
    def default_name(self) -> str:
        return self._default
