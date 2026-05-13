"""
DifyPlugin — FlaskMCP plugin that exposes Dify backend as MCP tools.

Registers:
  Tools:
    - dify_chat              — 对话型应用交互
    - dify_completion        — 文本生成
    - dify_run_workflow      — 运行工作流
    - dify_list_conversations — 列出会话
    - dify_get_messages      — 获取会话消息
    - dify_feedback          — 消息反馈
    - dify_app_info          — 获取应用信息

  Resources:
    - dify://conversations/{user}  — 用户会话列表
    - dify://app/info              — 应用参数信息

  Prompts:
    - dify_workflow_designer — 工作流设计提示词
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Optional

from loguru import logger

from flask_mcp.plugins.base import PluginBase
from flask_mcp.plugins.dify.config import DifyConfig
from flask_mcp.plugins.dify.service import DifyService

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


class DifyPlugin(PluginBase):
    """
    Dify integration plugin for FlaskMCP.

    Connects to a Dify backend and exposes Chat / Completion / Workflow
    capabilities as standard MCP tools.
    """

    name = "dify"
    description = "Dify backend integration — Chat, Completion, Workflow as MCP tools"
    version = "1.0.0"
    author = "FlaskMCP"

    def __init__(self, config: Optional[DifyConfig] = None):
        self._config = config or DifyConfig()
        self._service: Optional[DifyService] = None

    @property
    def service(self) -> DifyService:
        if self._service is None:
            self._service = DifyService(self._config)
        return self._service

    # ==================================================================
    # Plugin lifecycle
    # ==================================================================

    def setup(self, app: "FlaskMCPApp"):
        """Register all Dify tools, resources, and prompts."""
        svc = self.service
        logger.info("Dify Plugin: registering tools, resources, prompts …")

        # ---- Tools ---------------------------------------------------

        @app.tool(
            name="dify_chat",
            tags=["dify", "chat"],
            description="向 Dify 对话型应用发送消息并获取回复。支持多轮会话。",
        )
        async def dify_chat(
            query: str,
            conversation_id: str = "",
            user: str = "",
            inputs_json: str = "{}",
        ) -> dict:
            """向 Dify Chat 应用发消息。"""
            inputs = json.loads(inputs_json) if inputs_json else {}
            return await svc.chat(
                query=query,
                conversation_id=conversation_id or "",
                user=user or "",
                inputs=inputs,
            )

        @app.tool(
            name="dify_completion",
            tags=["dify", "completion"],
            description="调用 Dify 文本生成应用（Completion），传入变量获取生成结果。",
        )
        async def dify_completion(
            inputs_json: str = "{}",
            user: str = "",
        ) -> dict:
            """调用 Dify Completion 应用。"""
            inputs = json.loads(inputs_json) if inputs_json else {}
            return await svc.completion(inputs=inputs, user=user or "")

        @app.tool(
            name="dify_run_workflow",
            tags=["dify", "workflow"],
            description="运行 Dify 工作流，传入输入变量并获取工作流执行结果。",
        )
        async def dify_run_workflow(
            inputs_json: str = "{}",
            user: str = "",
        ) -> dict:
            """运行 Dify Workflow 应用。"""
            inputs = json.loads(inputs_json) if inputs_json else {}
            return await svc.run_workflow(inputs=inputs, user=user or "")

        @app.tool(
            name="dify_list_conversations",
            tags=["dify", "conversation"],
            description="列出 Dify 中指定用户的所有会话。",
        )
        async def dify_list_conversations(
            user: str = "",
            limit: int = 20,
        ) -> dict:
            """列出用户会话列表。"""
            return await svc.list_conversations(user=user or "", limit=limit)

        @app.tool(
            name="dify_get_messages",
            tags=["dify", "conversation"],
            description="获取 Dify 某个会话的历史消息列表。",
        )
        async def dify_get_messages(
            conversation_id: str,
            user: str = "",
            limit: int = 20,
        ) -> dict:
            """获取会话消息。"""
            return await svc.get_conversation_messages(
                conversation_id=conversation_id,
                user=user or "",
                limit=limit,
            )

        @app.tool(
            name="dify_feedback",
            tags=["dify", "feedback"],
            description="对 Dify 消息进行反馈（点赞/点踩）。",
        )
        async def dify_feedback(
            message_id: str,
            rating: str = "like",
            user: str = "",
        ) -> dict:
            """消息反馈。"""
            return await svc.feedback(
                message_id=message_id,
                rating=rating,
                user=user or "",
            )

        @app.tool(
            name="dify_app_info",
            tags=["dify", "info"],
            description="获取 Dify 应用的参数和元信息。",
        )
        async def dify_app_info() -> dict:
            """获取应用信息。"""
            return await svc.get_app_info()

        # ---- Resources -----------------------------------------------

        @app.resource(
            "dify://conversations/{user}",
            name="dify_conversations",
            mime_type="application/json",
            description="获取指定用户的 Dify 会话列表",
            tags=["dify"],
        )
        async def dify_conversations_resource(user: str) -> str:
            data = await svc.list_conversations(user=user)
            return json.dumps(data, ensure_ascii=False)

        @app.resource(
            "dify://app/info",
            name="dify_app_info_resource",
            mime_type="application/json",
            description="获取 Dify 应用参数信息",
            tags=["dify"],
        )
        async def dify_app_info_resource() -> str:
            data = await svc.get_app_info()
            return json.dumps(data, ensure_ascii=False)

        # ---- Prompts -------------------------------------------------

        @app.prompt(
            name="dify_workflow_designer",
            tags=["dify", "workflow"],
            description="帮助设计 Dify 工作流的输入输出变量。",
        )
        def dify_workflow_designer(task_description: str, input_vars: str = "", output_vars: str = "") -> str:
            """设计 Dify 工作流。"""
            return (
                f"你是一个 Dify 工作流设计专家。请根据以下任务需求，设计工作流的输入和输出变量。\n\n"
                f"任务描述: {task_description}\n"
                f"{'已有输入变量: ' + input_vars if input_vars else ''}\n"
                f"{'已有输出变量: ' + output_vars if output_vars else ''}\n\n"
                f"请输出:\n"
                f"1. 推荐的输入变量列表（变量名、类型、说明）\n"
                f"2. 推荐的输出变量列表\n"
                f"3. 建议的工作流步骤\n"
                f"4. 调用示例（JSON 格式的 inputs）\n"
            )

        logger.info(
            f"Dify Plugin registered: "
            f"{len([t for t in app.tool_registry.list_tools() if 'dify' in t.tags])} tools, "
            f"2 resources, 1 prompt"
        )

    def teardown(self, app: "FlaskMCPApp"):
        """Cleanup on plugin unload."""
        tool_names = [
            "dify_chat", "dify_completion", "dify_run_workflow",
            "dify_list_conversations", "dify_get_messages",
            "dify_feedback", "dify_app_info",
        ]
        for name in tool_names:
            app.tool_registry.remove(name)
        logger.info("Dify Plugin unloaded")
