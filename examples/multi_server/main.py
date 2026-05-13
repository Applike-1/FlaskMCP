"""
FlaskMCP Multi-Server Example
===============================

Demonstrates connecting to multiple external MCP servers
while also serving your own tools.

This example:
1. Runs a local MCP server with custom tools
2. Connects to external MCP servers defined in config
3. Aggregates all tools for the LangChain agent
"""

import asyncio
from flask_mcp import FlaskMCPApp, MCPConfig
from flask_mcp.core.config import ExternalMCPServer

# Configure with external servers
config = MCPConfig(
    external_servers=[
        ExternalMCPServer(
            name="math-server",
            url="http://localhost:5001",
            transport="streamable-http",
            enabled=True,
        ),
        ExternalMCPServer(
            name="weather-server",
            url="http://localhost:5002",
            transport="sse",
            enabled=True,
        ),
    ]
)

app = FlaskMCPApp("MultiServer", config=config)


@app.tool()
def search_docs(query: str) -> str:
    """Search internal documentation."""
    # Mock search
    return f"Found 3 results for '{query}': doc1.md, guide.md, api-ref.md"


@app.tool()
def create_ticket(title: str, description: str, priority: str = "medium") -> dict:
    """Create a support ticket."""
    return {
        "id": "TICKET-001",
        "title": title,
        "description": description,
        "priority": priority,
        "status": "open",
    }


if __name__ == "__main__":
    app.run(port=5000, debug=True)
