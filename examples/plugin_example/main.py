"""
FlaskMCP Plugin Example
========================

Shows how to use the plugin system to extend the framework
with modular functionality.
"""

from flask_mcp import FlaskMCPApp

app = FlaskMCPApp("PluginDemo")


# Register a built-in tool
@app.tool()
def echo(message: str) -> str:
    """Echo back a message."""
    return f"Echo: {message}"


if __name__ == "__main__":
    # Plugins in the ./plugins directory are auto-loaded
    app.run(debug=True)
