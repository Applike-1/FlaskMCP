"""
AgentManager — high-level agent management for FlaskMCP.

Manages multiple agent instances and provides a simplified API
for the web UI and REST endpoints.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional

from loguru import logger

from flask_mcp.agent.langchain_agent import LangChainMCPAgent

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


class AgentManager:
    """
    Manages LangChain MCP agents.

    Provides session management, agent lifecycle, and a unified chat API.
    """

    def __init__(self, app: "FlaskMCPApp"):
        self.app = app
        self._agent: Optional[LangChainMCPAgent] = None
        self._enabled = app.config.agent.enabled

    @property
    def agent(self) -> LangChainMCPAgent:
        """Get or create the LangChain agent."""
        if self._agent is None:
            self._agent = LangChainMCPAgent(self.app)
        return self._agent

    async def chat(self, message: str, session_id: str = "default") -> str:
        """
        Send a message and get a response from the agent.

        Args:
            message: User message text
            session_id: Conversation session ID

        Returns:
            Agent response string
        """
        if not self._enabled:
            return "Agent is disabled. Enable it in configuration."

        try:
            return await self.agent.chat(message, session_id=session_id)
        except Exception as e:
            logger.error(f"Agent chat error: {e}")
            raise

    async def stream_chat(self, message: str, session_id: str = "default"):
        """Stream a chat response."""
        if not self._enabled:
            yield "Agent is disabled."
            return

        async for chunk in self.agent.stream_chat(message, session_id=session_id):
            yield chunk

    def clear_session(self, session_id: str):
        """Clear a conversation session."""
        if self._agent:
            self._agent.clear_session(session_id)

    def clear_all_sessions(self):
        """Clear all conversation sessions."""
        if self._agent:
            self._agent.clear_all_sessions()

    def get_status(self) -> dict:
        """Get agent status information."""
        return {
            "enabled": self._enabled,
            "llm_provider": self.app.config.llm.provider,
            "llm_model": self.app.config.llm.model,
            "tools_count": len(self.app.tool_registry.list_tools()),
            "memory_enabled": self.app.config.agent.memory_enabled,
        }
