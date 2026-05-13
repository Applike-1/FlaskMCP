"""
ApiHubPlugin — FlaskMCP integration bus.

The API Hub is the central nervous system of the platform.
It discovers all registered capabilities (connectors) and lets
users build pipelines that chain them together.

Registers:
  Tools:
    - hub_list_connectors     — 列出所有已注册的能力接口
    - hub_connector_groups    — 按插件分组列出接口
    - hub_call                — 直接调用任意接口
    - hub_list_pipelines      — 列出所有管道
    - hub_create_pipeline     — 创建新管道
    - hub_run_pipeline        — 运行管道
    - hub_delete_pipeline     — 删除管道
    - hub_run_history         — 查看运行历史

  Resources:
    - hub://connectors        — 所有接口列表
    - hub://pipelines         — 所有管道列表

  Prompts:
    - hub_pipeline_designer   — 帮助设计能力编排管道
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Optional

from loguru import logger

from flask_mcp.plugins.base import PluginBase
from flask_mcp.plugins.api_hub.config import ApiHubConfig
from flask_mcp.plugins.api_hub.service import ApiHubService

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


class ApiHubPlugin(PluginBase):
    """
    API Hub plugin — the integration bus of FlaskMCP platform.

    Discovers all capabilities and provides a unified way to call
    any connector or chain them into pipelines.
    """

    name = "api_hub"
    description = "Integration bus: connects all capabilities, builds & runs pipelines"
    version = "1.0.0"
    author = "FlaskMCP"

    def __init__(self, config: Optional[ApiHubConfig] = None):
        self._config = config or ApiHubConfig()
        self._service: Optional[ApiHubService] = None

    def _get_service(self, app: "FlaskMCPApp") -> ApiHubService:
        if self._service is None:
            self._service = ApiHubService(self._config, app)
        return self._service

    def setup(self, app: "FlaskMCPApp"):
        logger.info("API Hub Plugin: registering tools, resources, prompts …")

        # Delay service creation to after all plugins loaded
        # Use a lazy accessor
        plugin_self = self

        def svc() -> ApiHubService:
            return plugin_self._get_service(app)

        # ---- Tools ---------------------------------------------------

        @app.tool(
            name="hub_list_connectors",
            tags=["hub", "integration"],
            description="列出平台所有已注册的能力接口（连接器），含调用统计。",
        )
        def hub_list_connectors() -> list:
            return svc().discover_connectors()

        @app.tool(
            name="hub_connector_groups",
            tags=["hub", "integration"],
            description="按插件/类别分组列出所有接口。",
        )
        def hub_connector_groups() -> dict:
            svc().discover_connectors()
            return svc().get_connector_groups()

        @app.tool(
            name="hub_call",
            tags=["hub", "integration"],
            description="通过接口平台直接调用任意能力接口。传入接口名和参数即可。",
        )
        async def hub_call(connector: str, arguments_json: str = "{}") -> dict:
            """直接调用任意连接器。"""
            args = json.loads(arguments_json) if arguments_json else {}
            return await svc().call_connector(connector, args)

        @app.tool(
            name="hub_list_pipelines",
            tags=["hub", "pipeline"],
            description="列出所有已创建的能力编排管道。",
        )
        def hub_list_pipelines() -> list:
            return svc().list_pipelines()

        @app.tool(
            name="hub_create_pipeline",
            tags=["hub", "pipeline"],
            description="创建一个新的能力编排管道。steps_json 为步骤数组。",
        )
        def hub_create_pipeline(
            name: str,
            description: str = "",
            steps_json: str = "[]",
        ) -> dict:
            """创建管道。steps_json 格式: [{"connector":"xxx","params":{},"output_map":{}}]"""
            steps = json.loads(steps_json) if steps_json else []
            return svc().create_pipeline(name=name, description=description, steps=steps)

        @app.tool(
            name="hub_run_pipeline",
            tags=["hub", "pipeline"],
            description="运行一个已创建的管道，传入初始输入参数。",
        )
        async def hub_run_pipeline(pipeline_id: str, input_json: str = "{}") -> dict:
            """运行管道。"""
            initial_input = json.loads(input_json) if input_json else {}
            return await svc().run_pipeline(pipeline_id, initial_input)

        @app.tool(
            name="hub_delete_pipeline",
            tags=["hub", "pipeline"],
            description="删除一个管道。",
        )
        def hub_delete_pipeline(pipeline_id: str) -> dict:
            ok = svc().delete_pipeline(pipeline_id)
            return {"success": ok, "deleted": pipeline_id}

        @app.tool(
            name="hub_run_history",
            tags=["hub", "pipeline"],
            description="查看管道运行历史记录。",
        )
        def hub_run_history(limit: int = 10) -> list:
            return svc().get_run_history(limit)

        # ---- Resources -----------------------------------------------

        @app.resource(
            "hub://connectors",
            name="hub_connectors",
            mime_type="application/json",
            description="所有已注册的能力接口列表",
            tags=["hub"],
        )
        def hub_connectors_resource() -> str:
            return json.dumps(svc().discover_connectors(), ensure_ascii=False)

        @app.resource(
            "hub://pipelines",
            name="hub_pipelines",
            mime_type="application/json",
            description="所有管道列表",
            tags=["hub"],
        )
        def hub_pipelines_resource() -> str:
            return json.dumps(svc().list_pipelines(), ensure_ascii=False)

        # ---- Prompts -------------------------------------------------

        @app.prompt(
            name="hub_pipeline_designer",
            tags=["hub", "pipeline"],
            description="帮助设计能力编排管道，根据需求自动选择接口并编排调用链。",
        )
        def hub_pipeline_designer(task: str, available_connectors: str = "") -> str:
            return (
                f"你是 FlaskMCP 能力编排专家。请根据任务需求设计一条管道。\n\n"
                f"## 任务需求\n{task}\n\n"
                f"## 可用接口\n"
                f"{'请先调用 hub_list_connectors 查看' if not available_connectors else available_connectors}\n\n"
                f"## 请输出\n"
                f"1. 管道名称和说明\n"
                f"2. 步骤列表（每步指定 connector、params、output_map）\n"
                f"3. 示例输入 JSON\n"
                f"4. 预期输出说明\n\n"
                f"输出格式:\n"
                f'{{"name":"管道名","description":"说明","steps":[{{"connector":"xxx","params":{{}},"output_map":{{}}}}]}}\n'
            )

        # ---- Register built-in pipelines (deferred) ---
        self._builtin_registered = False

        @app.flask_app.before_request
        def _register_builtins_once():
            if not plugin_self._builtin_registered and plugin_self._config.builtin_pipelines:
                plugin_self._builtin_registered = True
                try:
                    svc().register_builtin_pipelines()
                except Exception as e:
                    logger.debug(f"Builtin pipeline registration deferred: {e}")

        logger.info("API Hub Plugin registered: 8 tools, 2 resources, 1 prompt")

    def teardown(self, app: "FlaskMCPApp"):
        tool_names = [
            "hub_list_connectors", "hub_connector_groups", "hub_call",
            "hub_list_pipelines", "hub_create_pipeline", "hub_run_pipeline",
            "hub_delete_pipeline", "hub_run_history",
        ]
        for name in tool_names:
            app.tool_registry.remove(name)
        logger.info("API Hub Plugin unloaded")
