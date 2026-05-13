"""
FlaskMCP Agent Chat Example
=============================

A complete example showing how to set up an AI agent
with tool calling capabilities using LangChain + MCP.

Prerequisites:
    - Set OPENAI_API_KEY environment variable, or
    - Configure LLM in config.yaml (supports DeepSeek, local models, etc.)
"""

import os
from flask_mcp import FlaskMCPApp, MCPConfig
from flask_mcp.core.config import LLMConfig, AgentConfig

config = MCPConfig(
    llm=LLMConfig(
        provider="openai",
        model="gpt-4o",
        api_key=os.environ.get("OPENAI_API_KEY", ""),
        temperature=0.7,
        streaming=True,
    ),
    agent=AgentConfig(
        enabled=True,
        system_prompt=(
            "You are a helpful assistant with access to various tools. "
            "Use tools when appropriate to answer user questions. "
            "Always explain your reasoning."
        ),
        memory_enabled=True,
        max_iterations=10,
    ),
)

app = FlaskMCPApp("AgentChat", config=config)


# ---- Business tools for the agent ----

@app.tool(tags=["data"])
def query_database(sql: str) -> str:
    """Execute a SQL query on the business database (mock)."""
    return f"Query result: 42 rows returned for: {sql}"


@app.tool(tags=["data"])
def get_user_info(user_id: str) -> dict:
    """Look up user information by ID."""
    return {
        "id": user_id,
        "name": "Zhang San",
        "email": "zhangsan@example.com",
        "role": "admin",
        "created": "2024-01-15",
    }


@app.tool(tags=["action"])
def send_notification(user_id: str, message: str, channel: str = "email") -> dict:
    """Send a notification to a user."""
    return {
        "status": "sent",
        "user_id": user_id,
        "channel": channel,
        "message_preview": message[:50],
    }


@app.tool(tags=["analytics"])
def get_dashboard_stats() -> dict:
    """Get dashboard statistics."""
    return {
        "total_users": 1523,
        "active_today": 342,
        "revenue_mtd": 125000,
        "tickets_open": 18,
    }


@app.resource("docs://api-reference", mime_type="text/markdown")
def api_reference() -> str:
    """API reference documentation."""
    return """# API Reference
## Endpoints
- GET /api/health — Health check
- GET /api/tools — List tools
- POST /api/chat — Chat with agent
"""


if __name__ == "__main__":
    app.run(debug=True)
