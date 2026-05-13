"""Tests for the FlaskMCPApp main application class."""

import json
import pytest
from flask_mcp.core.app import FlaskMCPApp


class TestFlaskMCPApp:

    def setup_method(self):
        self.app = FlaskMCPApp("TestApp")

    def test_app_creation(self):
        assert self.app.name == "TestApp"
        assert len(self.app.tool_registry.list_tools()) == 0

    def test_tool_decorator(self):
        @self.app.tool()
        def add(a: int, b: int) -> int:
            """Add two numbers."""
            return a + b

        tools = self.app.tool_registry.list_tools()
        assert len(tools) == 1
        assert tools[0].name == "add"

    def test_resource_decorator(self):
        @self.app.resource("test://{name}")
        def read_test(name: str) -> str:
            """Read test."""
            return f"Content: {name}"

        resources = self.app.resource_registry.list_resources()
        assert len(resources) == 1

    def test_prompt_decorator(self):
        @self.app.prompt()
        def my_prompt(text: str) -> str:
            """My prompt."""
            return f"Process: {text}"

        prompts = self.app.prompt_registry.list_prompts()
        assert len(prompts) == 1

    def test_flask_app_health_endpoint(self):
        @self.app.tool()
        def dummy(x: int) -> int:
            return x

        client = self.app.flask_app.test_client()
        response = client.get("/api/health")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["status"] == "ok"
        assert data["tools"] == 1

    def test_flask_app_tools_list(self):
        @self.app.tool()
        def add(a: int, b: int) -> int:
            """Add."""
            return a + b

        client = self.app.flask_app.test_client()
        response = client.get("/api/tools")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert len(data) == 1
        assert data[0]["name"] == "add"

    def test_flask_app_tool_call(self):
        @self.app.tool()
        def multiply(a: int, b: int) -> int:
            """Multiply."""
            return a * b

        client = self.app.flask_app.test_client()
        response = client.post(
            "/api/tools/multiply/call",
            json={"arguments": {"a": 3, "b": 7}},
            content_type="application/json",
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["result"] == 21


class TestMCPProtocol:

    def setup_method(self):
        self.app = FlaskMCPApp("MCPTest")

        @self.app.tool()
        def add(a: int, b: int) -> int:
            """Add two numbers."""
            return a + b

        @self.app.resource("config://test")
        def test_config() -> str:
            """Test config."""
            return '{"test": true}'

        self.client = self.app.flask_app.test_client()

    def test_mcp_initialize(self):
        response = self.client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "test", "version": "0.1.0"},
                },
                "id": "1",
            },
            content_type="application/json",
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["result"]["protocolVersion"] == "2024-11-05"

    def test_mcp_tools_list(self):
        response = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "tools/list", "params": {}, "id": "2"},
            content_type="application/json",
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        tools = data["result"]["tools"]
        assert len(tools) == 1
        assert tools[0]["name"] == "add"

    def test_mcp_tools_call(self):
        response = self.client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "method": "tools/call",
                "params": {"name": "add", "arguments": {"a": 5, "b": 3}},
                "id": "3",
            },
            content_type="application/json",
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        content = data["result"]["content"]
        assert content[0]["text"] == "8"
        assert data["result"]["isError"] is False

    def test_mcp_resources_list(self):
        response = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "resources/list", "params": {}, "id": "4"},
            content_type="application/json",
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        resources = data["result"]["resources"]
        assert len(resources) == 1

    def test_mcp_method_not_found(self):
        response = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "nonexistent", "params": {}, "id": "99"},
            content_type="application/json",
        )
        assert response.status_code == 200
        data = json.loads(response.data)
        assert "error" in data
        assert data["error"]["code"] == -32601
