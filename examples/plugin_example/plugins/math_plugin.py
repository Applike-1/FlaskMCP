"""
Math Plugin — example FlaskMCP plugin.

Demonstrates how to create a plugin that registers
tools, resources, and prompts.
"""

from flask_mcp.plugins.base import PluginBase


class MathPlugin(PluginBase):
    name = "math_tools"
    description = "Provides mathematical calculation tools"
    version = "1.0.0"
    author = "FlaskMCP"

    def setup(self, app):
        @app.tool(tags=["math"])
        def square(n: float) -> float:
            """Calculate the square of a number."""
            return n * n

        @app.tool(tags=["math"])
        def factorial(n: int) -> int:
            """Calculate the factorial of a number."""
            if n < 0:
                raise ValueError("n must be non-negative")
            result = 1
            for i in range(2, n + 1):
                result *= i
            return result

        @app.tool(tags=["math"])
        def fibonacci(n: int) -> list:
            """Generate Fibonacci sequence of length n."""
            if n <= 0:
                return []
            seq = [0, 1]
            while len(seq) < n:
                seq.append(seq[-1] + seq[-2])
            return seq[:n]
