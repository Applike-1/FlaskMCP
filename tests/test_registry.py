"""Tests for the tool, resource, and prompt registries."""

import asyncio
import pytest
from flask_mcp.core.registry import ToolRegistry, ResourceRegistry, PromptRegistry


class TestToolRegistry:

    def test_register_decorator(self):
        registry = ToolRegistry()

        @registry.register
        def add(a: int, b: int) -> int:
            """Add two numbers."""
            return a + b

        tools = registry.list_tools()
        assert len(tools) == 1
        assert tools[0].name == "add"
        assert tools[0].description == "Add two numbers."

    def test_register_with_custom_name(self):
        registry = ToolRegistry()

        @registry.register(name="custom_add", description="Custom add")
        def add(a: int, b: int) -> int:
            return a + b

        tool = registry.get("custom_add")
        assert tool is not None
        assert tool.description == "Custom add"

    def test_register_with_tags(self):
        registry = ToolRegistry()

        @registry.register(tags=["math", "basic"])
        def multiply(a: int, b: int) -> int:
            """Multiply."""
            return a * b

        tool = registry.get("multiply")
        assert tool.tags == ["math", "basic"]

    def test_call_tool(self):
        registry = ToolRegistry()

        @registry.register
        def add(a: int, b: int) -> int:
            """Add."""
            return a + b

        result = asyncio.get_event_loop().run_until_complete(
            registry.call("add", {"a": 3, "b": 5})
        )
        assert result == 8

    def test_call_async_tool(self):
        registry = ToolRegistry()

        @registry.register
        async def async_add(a: int, b: int) -> int:
            """Async add."""
            return a + b

        result = asyncio.get_event_loop().run_until_complete(
            registry.call("async_add", {"a": 10, "b": 20})
        )
        assert result == 30

    def test_remove_tool(self):
        registry = ToolRegistry()

        @registry.register
        def temp(x: int) -> int:
            return x

        assert registry.remove("temp") is True
        assert registry.get("temp") is None
        assert registry.remove("nonexistent") is False

    def test_disable_tool(self):
        registry = ToolRegistry()

        @registry.register
        def tool_a(x: int) -> int:
            return x

        tool_a_def = registry.get("tool_a")
        tool_a_def.enabled = False

        assert len(registry.list_tools()) == 0
        assert len(registry.list_tools(include_disabled=True)) == 1

    def test_input_schema_extraction(self):
        registry = ToolRegistry()

        @registry.register
        def search(query: str, limit: int = 10) -> list:
            """Search."""
            return []

        tool = registry.get("search")
        schema = tool.input_schema
        assert "query" in schema["properties"]
        assert schema["properties"]["query"]["type"] == "string"
        assert "query" in schema["required"]
        assert "limit" not in schema.get("required", [])


class TestResourceRegistry:

    def test_register_resource(self):
        registry = ResourceRegistry()

        @registry.register("greeting://{name}")
        def greet(name: str) -> str:
            """Greet someone."""
            return f"Hello, {name}!"

        resources = registry.list_resources()
        assert len(resources) == 1
        assert resources[0].uri == "greeting://{name}"

    def test_read_resource(self):
        registry = ResourceRegistry()

        @registry.register("config://app")
        def app_config() -> str:
            """Get config."""
            return '{"key": "value"}'

        result = asyncio.get_event_loop().run_until_complete(
            registry.read("config://app")
        )
        assert result == '{"key": "value"}'


class TestPromptRegistry:

    def test_register_prompt(self):
        registry = PromptRegistry()

        @registry.register
        def summarize(text: str) -> str:
            """Summarize text."""
            return f"Summarize: {text}"

        prompts = registry.list_prompts()
        assert len(prompts) == 1
        assert prompts[0].name == "summarize"

    def test_render_prompt(self):
        registry = PromptRegistry()

        @registry.register
        def greet(name: str, style: str = "friendly") -> str:
            """Generate greeting."""
            return f"{style} hello to {name}"

        result = asyncio.get_event_loop().run_until_complete(
            registry.render("greet", name="Alice", style="formal")
        )
        assert result == "formal hello to Alice"

    def test_prompt_arguments(self):
        registry = PromptRegistry()

        @registry.register
        def review(code: str, language: str = "python") -> str:
            """Code review."""
            return f"Review {language}: {code}"

        prompt = registry.get("review")
        args = prompt.arguments
        assert len(args) == 2
        assert args[0]["name"] == "code"
        assert args[0]["required"] is True
        assert args[1]["name"] == "language"
        assert args[1]["required"] is False
