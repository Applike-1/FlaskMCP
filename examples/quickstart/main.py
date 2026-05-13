"""
FlaskMCP Quickstart Example
============================

A minimal example showing how to create an MCP server with tools,
resources, and prompts using the FlaskMCP framework.

Run:
    python main.py

Then visit:
    http://localhost:5000/admin     — Web management UI
    http://localhost:5000/api/health — Health check
    http://localhost:5000/mcp        — MCP endpoint
"""

from flask_mcp import FlaskMCPApp

app = FlaskMCPApp("QuickStart")


# ---- Tools ----

@app.tool()
def add(a: int, b: int) -> int:
    """Add two numbers together."""
    return a + b


@app.tool()
def multiply(a: int, b: int) -> int:
    """Multiply two numbers."""
    return a * b


@app.tool()
def get_weather(city: str, unit: str = "celsius") -> str:
    """Get current weather for a city (mock)."""
    return f"Weather in {city}: 22° {unit[0].upper()}, partly cloudy"


@app.tool(tags=["text"])
def word_count(text: str) -> int:
    """Count the number of words in a text."""
    return len(text.split())


# ---- Resources ----

@app.resource("greeting://{name}")
def get_greeting(name: str) -> str:
    """Get a personalized greeting."""
    return f"Hello, {name}! Welcome to FlaskMCP."


@app.resource("config://settings", mime_type="application/json")
def get_settings() -> str:
    """Get application settings."""
    import json
    return json.dumps({
        "theme": "dark",
        "language": "zh-CN",
        "debug": False,
    })


# ---- Prompts ----

@app.prompt()
def summarize(text: str) -> str:
    """Generate a text summarization prompt."""
    return f"Please summarize the following text concisely:\n\n{text}"


@app.prompt()
def translate(text: str, target_lang: str = "English") -> str:
    """Generate a translation prompt."""
    return f"Please translate the following text to {target_lang}:\n\n{text}"


if __name__ == "__main__":
    app.run(debug=True)
