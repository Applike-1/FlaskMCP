"""
FlaskMCP Registry — manages tools, resources, and prompts.

Provides decorator-based registration similar to Flask's route decorators
and MCP SDK's @mcp.tool() pattern.
"""

from __future__ import annotations

import inspect
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from loguru import logger
from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Schema helpers
# ---------------------------------------------------------------------------

def _extract_json_schema(func: Callable) -> dict[str, Any]:
    """Extract a JSON Schema-compatible input schema from a function's type hints."""
    sig = inspect.signature(func)
    properties: dict[str, Any] = {}
    required: list[str] = []

    type_map = {
        str: "string",
        int: "integer",
        float: "number",
        bool: "boolean",
        list: "array",
        dict: "object",
    }

    for name, param in sig.parameters.items():
        if name in ("self", "cls", "ctx", "context"):
            continue

        annotation = param.annotation
        prop: dict[str, Any] = {}

        if annotation != inspect.Parameter.empty:
            prop["type"] = type_map.get(annotation, "string")
        else:
            prop["type"] = "string"

        if param.default != inspect.Parameter.empty:
            prop["default"] = param.default
        else:
            required.append(name)

        properties[name] = prop

    schema = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


# ---------------------------------------------------------------------------
# Data classes for registered items
# ---------------------------------------------------------------------------

@dataclass
class ToolDefinition:
    """Represents a registered MCP tool."""

    name: str
    description: str
    func: Callable
    input_schema: dict[str, Any] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    enabled: bool = True

    def to_mcp_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


@dataclass
class ResourceDefinition:
    """Represents a registered MCP resource."""

    uri: str
    name: str
    description: str
    func: Callable
    mime_type: str = "text/plain"
    tags: list[str] = field(default_factory=list)
    enabled: bool = True

    def to_mcp_dict(self) -> dict[str, Any]:
        return {
            "uri": self.uri,
            "name": self.name,
            "description": self.description,
            "mimeType": self.mime_type,
        }


@dataclass
class PromptDefinition:
    """Represents a registered MCP prompt."""

    name: str
    description: str
    func: Callable
    arguments: list[dict[str, Any]] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    enabled: bool = True

    def to_mcp_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "arguments": self.arguments,
        }


# ---------------------------------------------------------------------------
# Registries
# ---------------------------------------------------------------------------

class ToolRegistry:
    """Registry for MCP tools."""

    def __init__(self):
        self._tools: dict[str, ToolDefinition] = {}

    def register(
        self,
        func: Optional[Callable] = None,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[list[str]] = None,
    ) -> Callable:
        """
        Register a function as an MCP tool.

        Can be used as:
            @registry.register
            def my_tool(...): ...

            @registry.register(name="custom_name")
            def my_tool(...): ...
        """

        def decorator(fn: Callable) -> Callable:
            tool_name = name or fn.__name__
            tool_desc = description or fn.__doc__ or ""
            tool_desc = tool_desc.strip()
            schema = _extract_json_schema(fn)

            tool_def = ToolDefinition(
                name=tool_name,
                description=tool_desc,
                func=fn,
                input_schema=schema,
                tags=tags or [],
            )
            self._tools[tool_name] = tool_def
            logger.debug(f"Registered tool: {tool_name}")
            return fn

        if func is not None:
            return decorator(func)
        return decorator

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

    def list_tools(self, include_disabled: bool = False) -> list[ToolDefinition]:
        tools = list(self._tools.values())
        if not include_disabled:
            tools = [t for t in tools if t.enabled]
        return tools

    def remove(self, name: str) -> bool:
        return self._tools.pop(name, None) is not None

    async def call(self, name: str, arguments: dict[str, Any]) -> Any:
        tool = self._tools.get(name)
        if not tool:
            raise KeyError(f"Tool not found: {name}")
        if not tool.enabled:
            raise RuntimeError(f"Tool is disabled: {name}")

        func = tool.func
        if inspect.iscoroutinefunction(func):
            return await func(**arguments)
        return func(**arguments)


class ResourceRegistry:
    """Registry for MCP resources."""

    def __init__(self):
        self._resources: dict[str, ResourceDefinition] = {}

    def register(
        self,
        uri: Optional[str] = None,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
        mime_type: str = "text/plain",
        tags: Optional[list[str]] = None,
    ) -> Callable:
        """
        Register a function as an MCP resource.

        Usage:
            @registry.register("file://docs/{name}")
            def read_doc(name: str): ...
        """

        def decorator(fn: Callable) -> Callable:
            res_uri = uri or f"resource://{fn.__name__}"
            res_name = name or fn.__name__
            res_desc = description or fn.__doc__ or ""
            res_desc = res_desc.strip()

            res_def = ResourceDefinition(
                uri=res_uri,
                name=res_name,
                description=res_desc,
                func=fn,
                mime_type=mime_type,
                tags=tags or [],
            )
            self._resources[res_uri] = res_def
            logger.debug(f"Registered resource: {res_uri}")
            return fn

        return decorator

    def get(self, uri: str) -> Optional[ResourceDefinition]:
        return self._resources.get(uri)

    def list_resources(self, include_disabled: bool = False) -> list[ResourceDefinition]:
        resources = list(self._resources.values())
        if not include_disabled:
            resources = [r for r in resources if r.enabled]
        return resources

    async def read(self, uri: str, **kwargs) -> Any:
        resource = self._resources.get(uri)
        if not resource:
            raise KeyError(f"Resource not found: {uri}")
        func = resource.func
        if inspect.iscoroutinefunction(func):
            return await func(**kwargs)
        return func(**kwargs)


class PromptRegistry:
    """Registry for MCP prompts."""

    def __init__(self):
        self._prompts: dict[str, PromptDefinition] = {}

    def register(
        self,
        func: Optional[Callable] = None,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[list[str]] = None,
    ) -> Callable:
        """
        Register a function as an MCP prompt.

        Usage:
            @registry.register
            def greet(name: str, style: str = "friendly"): ...
        """

        def decorator(fn: Callable) -> Callable:
            prompt_name = name or fn.__name__
            prompt_desc = description or fn.__doc__ or ""
            prompt_desc = prompt_desc.strip()

            # Extract arguments from function signature
            sig = inspect.signature(fn)
            arguments = []
            for pname, param in sig.parameters.items():
                if pname in ("self", "cls"):
                    continue
                arg = {"name": pname, "required": param.default == inspect.Parameter.empty}
                if param.annotation != inspect.Parameter.empty:
                    ann = param.annotation
                    if isinstance(ann, str):
                        arg["type"] = ann
                    elif hasattr(ann, "__name__"):
                        arg["type"] = ann.__name__
                    else:
                        arg["type"] = str(ann)
                arguments.append(arg)

            prompt_def = PromptDefinition(
                name=prompt_name,
                description=prompt_desc,
                func=fn,
                arguments=arguments,
                tags=tags or [],
            )
            self._prompts[prompt_name] = prompt_def
            logger.debug(f"Registered prompt: {prompt_name}")
            return fn

        if func is not None:
            return decorator(func)
        return decorator

    def get(self, name: str) -> Optional[PromptDefinition]:
        return self._prompts.get(name)

    def list_prompts(self, include_disabled: bool = False) -> list[PromptDefinition]:
        prompts = list(self._prompts.values())
        if not include_disabled:
            prompts = [p for p in prompts if p.enabled]
        return prompts

    async def render(self, name: str, **kwargs) -> Any:
        prompt = self._prompts.get(name)
        if not prompt:
            raise KeyError(f"Prompt not found: {name}")
        func = prompt.func
        if inspect.iscoroutinefunction(func):
            return await func(**kwargs)
        return func(**kwargs)
