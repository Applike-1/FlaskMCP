"""
LangChainMCPAgent — LangChain-based agent with MCP tool integration.

Wraps MCP tools as LangChain tools and uses LangGraph's ReAct agent
to provide intelligent tool calling with memory support.
"""

from __future__ import annotations

import asyncio
import inspect
from typing import TYPE_CHECKING, Any, Optional

from loguru import logger

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


class MCPToolWrapper:
    """
    Wraps a FlaskMCP ToolDefinition as a LangChain-compatible tool.

    This allows MCP tools to be used directly with LangChain agents
    and LangGraph workflows.
    """

    def __init__(self, tool_def):
        self.tool_def = tool_def
        self.name = tool_def.name
        self.description = tool_def.description
        self.args_schema = tool_def.input_schema

    def to_langchain_tool(self):
        """Convert to a LangChain Tool object."""
        from langchain_core.tools import StructuredTool

        tool_def = self.tool_def

        def _run(**kwargs) -> str:
            func = tool_def.func
            if inspect.iscoroutinefunction(func):
                loop = asyncio.new_event_loop()
                result = loop.run_until_complete(func(**kwargs))
                loop.close()
            else:
                result = func(**kwargs)
            return str(result)

        async def _arun(**kwargs) -> str:
            func = tool_def.func
            if inspect.iscoroutinefunction(func):
                return str(await func(**kwargs))
            return str(func(**kwargs))

        return StructuredTool.from_function(
            func=_run,
            coroutine=_arun,
            name=self.name,
            description=self.description,
        )


class LangChainMCPAgent:
    """
    A LangChain agent that uses MCP tools for decision-making.

    Features:
    - Automatic MCP tool → LangChain tool conversion
    - Conversation memory (buffer / summary)
    - Streaming support
    - Multi-session management
    """

    def __init__(self, app: "FlaskMCPApp"):
        self.app = app
        self.config = app.config.agent
        self.llm_config = app.config.llm
        self._llm = None
        self._sessions: dict[str, Any] = {}  # session_id -> memory

    @property
    def llm(self):
        """Lazy-initialize the LLM."""
        if self._llm is None:
            self._llm = self._create_llm()
        return self._llm

    def _create_llm(self):
        """Create the LLM based on configuration."""
        provider = self.llm_config.provider.lower()

        if provider == "openai":
            from langchain_openai import ChatOpenAI

            kwargs = {
                "model": self.llm_config.model,
                "temperature": self.llm_config.temperature,
                "max_tokens": self.llm_config.max_tokens,
                "streaming": self.llm_config.streaming,
            }
            if self.llm_config.api_key:
                kwargs["api_key"] = self.llm_config.api_key
            if self.llm_config.base_url:
                kwargs["base_url"] = self.llm_config.base_url
            return ChatOpenAI(**kwargs)

        elif provider == "anthropic":
            from langchain_community.chat_models import ChatAnthropic

            return ChatAnthropic(
                model=self.llm_config.model,
                temperature=self.llm_config.temperature,
                max_tokens=self.llm_config.max_tokens,
                anthropic_api_key=self.llm_config.api_key,
            )

        else:
            # Generic OpenAI-compatible endpoint (DeepSeek, local models, etc.)
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(
                model=self.llm_config.model,
                temperature=self.llm_config.temperature,
                max_tokens=self.llm_config.max_tokens,
                streaming=self.llm_config.streaming,
                api_key=self.llm_config.api_key or "not-needed",
                base_url=self.llm_config.base_url,
            )

    def _get_langchain_tools(self) -> list:
        """Convert all registered MCP tools to LangChain tools."""
        tools = []
        for tool_def in self.app.tool_registry.list_tools():
            wrapper = MCPToolWrapper(tool_def)
            tools.append(wrapper.to_langchain_tool())
        return tools

    def _get_memory(self, session_id: str):
        """Get or create conversation memory for a session."""
        if session_id not in self._sessions:
            from langchain.memory import ConversationBufferMemory

            self._sessions[session_id] = ConversationBufferMemory(
                memory_key="chat_history",
                return_messages=True,
                max_token_limit=self.config.memory_max_tokens,
            )
        return self._sessions[session_id]

    async def chat(self, message: str, session_id: str = "default") -> str:
        """
        Send a message to the agent and get a response.

        Args:
            message: User message
            session_id: Session identifier for memory management

        Returns:
            Agent's response string
        """
        tools = self._get_langchain_tools()

        try:
            # Try LangGraph ReAct agent first
            return await self._chat_langgraph(message, tools, session_id)
        except ImportError:
            logger.warning("LangGraph not available, falling back to basic chain")
            return await self._chat_basic(message, tools, session_id)

    async def _chat_langgraph(self, message: str, tools: list, session_id: str) -> str:
        """Chat using LangGraph ReAct agent."""
        from langgraph.prebuilt import create_react_agent

        agent = create_react_agent(self.llm, tools)

        # Build messages
        messages = [{"role": "system", "content": self.config.system_prompt}]

        # Add memory if enabled
        if self.config.memory_enabled:
            memory = self._get_memory(session_id)
            history = memory.load_memory_variables({})
            chat_history = history.get("chat_history", [])
            for msg in chat_history:
                if hasattr(msg, "type") and hasattr(msg, "content"):
                    messages.append({"role": msg.type, "content": msg.content})

        messages.append({"role": "user", "content": message})

        # Invoke agent
        result = await agent.ainvoke({"messages": messages})

        # Extract response
        response_messages = result.get("messages", [])
        if response_messages:
            last_msg = response_messages[-1]
            response = last_msg.content if hasattr(last_msg, "content") else str(last_msg)
        else:
            response = "No response generated."

        # Save to memory
        if self.config.memory_enabled:
            memory = self._get_memory(session_id)
            memory.save_context({"input": message}, {"output": response})

        return response

    async def _chat_basic(self, message: str, tools: list, session_id: str) -> str:
        """Fallback: basic LLM chain without LangGraph."""
        from langchain_core.messages import HumanMessage, SystemMessage

        messages = [
            SystemMessage(content=self.config.system_prompt),
            HumanMessage(content=message),
        ]

        if tools:
            llm_with_tools = self.llm.bind_tools(tools)
            response = await llm_with_tools.ainvoke(messages)
        else:
            response = await self.llm.ainvoke(messages)

        return response.content if hasattr(response, "content") else str(response)

    async def stream_chat(self, message: str, session_id: str = "default"):
        """
        Stream a chat response token by token.

        Yields:
            str: Token chunks
        """
        from langchain_core.messages import HumanMessage, SystemMessage

        messages = [
            SystemMessage(content=self.config.system_prompt),
            HumanMessage(content=message),
        ]

        tools = self._get_langchain_tools()
        if tools:
            llm = self.llm.bind_tools(tools)
        else:
            llm = self.llm

        async for chunk in llm.astream(messages):
            if hasattr(chunk, "content") and chunk.content:
                yield chunk.content

    def clear_session(self, session_id: str):
        """Clear memory for a session."""
        self._sessions.pop(session_id, None)

    def clear_all_sessions(self):
        """Clear all session memories."""
        self._sessions.clear()
