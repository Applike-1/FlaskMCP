"""
FlaskMCP CLI — command-line interface for managing FlaskMCP applications.

Usage:
    flaskmcp run                    # Run with default config
    flaskmcp run --config my.yaml   # Run with custom config
    flaskmcp init                   # Generate a starter project
    flaskmcp config                 # Generate a default config file
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def cmd_run(args):
    """Run the FlaskMCP application."""
    from flask_mcp.core.config import MCPConfig
    from flask_mcp.core.app import FlaskMCPApp

    config = MCPConfig.load(args.config)
    app = FlaskMCPApp(name=args.name or config.server.name, config=config)
    app.run(host=args.host, port=args.port, debug=args.debug)


def cmd_init(args):
    """Generate a starter FlaskMCP project."""
    project_dir = Path(args.directory)
    project_dir.mkdir(parents=True, exist_ok=True)

    # Generate main.py
    main_py = project_dir / "main.py"
    main_py.write_text('''\
"""FlaskMCP Application — auto-generated starter."""

from flask_mcp import FlaskMCPApp

app = FlaskMCPApp("MyApp")


@app.tool()
def add(a: int, b: int) -> int:
    """Add two numbers together."""
    return a + b


@app.tool()
def multiply(a: int, b: int) -> int:
    """Multiply two numbers."""
    return a * b


@app.resource("greeting://{name}")
def get_greeting(name: str) -> str:
    """Get a personalized greeting."""
    return f"Hello, {name}!"


@app.prompt()
def summarize(text: str) -> str:
    """Generate a summarization prompt."""
    return f"Please summarize the following text:\\n\\n{text}"


if __name__ == "__main__":
    app.run()
''', encoding="utf-8")

    # Generate config.yaml
    from flask_mcp.core.config import MCPConfig
    config = MCPConfig()
    config.to_yaml(project_dir / "config.yaml")

    # Generate plugins directory
    (project_dir / "plugins").mkdir(exist_ok=True)
    (project_dir / "plugins" / "__init__.py").touch()

    print(f"Project initialized at: {project_dir}")
    print(f"  main.py      — Application entry point")
    print(f"  config.yaml  — Configuration file")
    print(f"  plugins/     — Plugin directory")
    print(f"\nRun with: python main.py")


def cmd_config(args):
    """Generate a default configuration file."""
    from flask_mcp.core.config import MCPConfig
    config = MCPConfig()
    output = Path(args.output)
    config.to_yaml(output)
    print(f"Default config written to: {output}")


def main():
    parser = argparse.ArgumentParser(
        prog="flaskmcp",
        description="FlaskMCP — A general-purpose MCP framework based on Flask and LangChain",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # run
    run_parser = subparsers.add_parser("run", help="Run the FlaskMCP application")
    run_parser.add_argument("--config", "-c", help="Path to config file")
    run_parser.add_argument("--name", "-n", help="Application name")
    run_parser.add_argument("--host", default=None, help="Host to bind to")
    run_parser.add_argument("--port", "-p", type=int, default=None, help="Port to bind to")
    run_parser.add_argument("--debug", "-d", action="store_true", help="Enable debug mode")

    # init
    init_parser = subparsers.add_parser("init", help="Generate a starter project")
    init_parser.add_argument("directory", nargs="?", default=".", help="Project directory")

    # config
    config_parser = subparsers.add_parser("config", help="Generate a default config file")
    config_parser.add_argument("--output", "-o", default="config.yaml", help="Output path")

    args = parser.parse_args()

    if args.command == "run":
        cmd_run(args)
    elif args.command == "init":
        cmd_init(args)
    elif args.command == "config":
        cmd_config(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
