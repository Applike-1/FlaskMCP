"""FlaskMCP custom exceptions."""


class FlaskMCPError(Exception):
    """Base exception for FlaskMCP framework."""

    def __init__(self, message: str = "", code: int = 500):
        self.message = message
        self.code = code
        super().__init__(self.message)


class ToolNotFoundError(FlaskMCPError):
    """Raised when a requested tool is not found in the registry."""

    def __init__(self, tool_name: str):
        super().__init__(f"Tool not found: {tool_name}", code=404)


class ResourceNotFoundError(FlaskMCPError):
    """Raised when a requested resource is not found."""

    def __init__(self, resource_uri: str):
        super().__init__(f"Resource not found: {resource_uri}", code=404)


class PromptNotFoundError(FlaskMCPError):
    """Raised when a requested prompt is not found."""

    def __init__(self, prompt_name: str):
        super().__init__(f"Prompt not found: {prompt_name}", code=404)


class ServerConnectionError(FlaskMCPError):
    """Raised when connection to an MCP server fails."""

    def __init__(self, server_url: str, detail: str = ""):
        msg = f"Failed to connect to MCP server: {server_url}"
        if detail:
            msg += f" ({detail})"
        super().__init__(msg, code=502)


class ConfigurationError(FlaskMCPError):
    """Raised when there is a configuration error."""

    def __init__(self, detail: str):
        super().__init__(f"Configuration error: {detail}", code=400)


class PluginError(FlaskMCPError):
    """Raised when a plugin encounters an error."""

    def __init__(self, plugin_name: str, detail: str = ""):
        msg = f"Plugin error [{plugin_name}]"
        if detail:
            msg += f": {detail}"
        super().__init__(msg, code=500)


class AgentError(FlaskMCPError):
    """Raised when an agent encounters an error."""

    def __init__(self, detail: str = ""):
        super().__init__(f"Agent error: {detail}", code=500)
