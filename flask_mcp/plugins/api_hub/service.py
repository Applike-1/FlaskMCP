"""
API Hub Service — the integration bus.

Core concepts:
  - **Connector**: a registered capability endpoint (maps to an MCP tool).
  - **Pipeline**: an ordered chain of connectors where each step's output
    feeds into the next step's input.

The Hub auto-discovers connectors from loaded plugins (any registered MCP
tool), and lets users build & run pipelines that wire them together.
"""

from __future__ import annotations

import asyncio
import copy
import inspect
import json
import time
import uuid
from typing import Any, Optional

from loguru import logger

from flask_mcp.plugins.api_hub.config import (
    ApiHubConfig,
    PipelineConfig,
    PipelineStepConfig,
)


class Connector:
    """Metadata wrapper for a registered capability endpoint."""

    def __init__(self, name: str, description: str, tags: list[str], plugin: str = ""):
        self.name = name
        self.description = description
        self.tags = tags
        self.plugin = plugin
        self.call_count = 0
        self.last_called: float = 0
        self.avg_latency: float = 0


class ApiHubService:
    """
    Integration bus that connects all platform capabilities.

    - Auto-discovers connectors from the FlaskMCP tool registry.
    - Manages pipelines (create / list / run).
    - Routes calls between capabilities with input/output mapping.
    """

    def __init__(self, config: ApiHubConfig, app: Any):
        self.config = config
        self.app = app  # FlaskMCPApp reference
        self._pipelines: dict[str, PipelineConfig] = {}
        self._connectors: dict[str, Connector] = {}
        self._run_history: list[dict] = []

    # ------------------------------------------------------------------
    # Connector discovery
    # ------------------------------------------------------------------

    def discover_connectors(self) -> list[dict[str, Any]]:
        """Scan the tool registry and build connector metadata."""
        self._connectors.clear()
        tools = self.app.tool_registry.list_tools()
        for t in tools:
            plugin_name = ""
            for tag in t.tags:
                if tag in ("tts", "dify", "digital_human", "resume", "ai"):
                    plugin_name = tag
                    break
            self._connectors[t.name] = Connector(
                name=t.name,
                description=t.description,
                tags=t.tags,
                plugin=plugin_name,
            )
        return self.list_connectors()

    def list_connectors(self) -> list[dict[str, Any]]:
        if not self._connectors:
            self.discover_connectors()
        result = []
        for c in self._connectors.values():
            result.append({
                "name": c.name,
                "description": c.description,
                "tags": c.tags,
                "plugin": c.plugin,
                "call_count": c.call_count,
                "avg_latency_ms": round(c.avg_latency * 1000, 1),
            })
        return result

    def get_connector_groups(self) -> dict[str, list[dict]]:
        """Group connectors by plugin/category."""
        groups: dict[str, list[dict]] = {}
        for c in self.list_connectors():
            group = c["plugin"] or "other"
            groups.setdefault(group, []).append(c)
        return groups

    # ------------------------------------------------------------------
    # Direct call (route to any connector)
    # ------------------------------------------------------------------

    async def call_connector(self, name: str, arguments: dict) -> dict[str, Any]:
        """Call any registered connector (MCP tool) by name."""
        tool_def = self.app.tool_registry.get(name)
        if not tool_def:
            raise ValueError(f"Connector not found: {name}")

        t0 = time.time()
        func = tool_def.func
        if inspect.iscoroutinefunction(func):
            result = await func(**arguments)
        else:
            result = func(**arguments)
        elapsed = time.time() - t0

        # Update connector stats
        conn = self._connectors.get(name)
        if conn:
            conn.call_count += 1
            conn.last_called = time.time()
            conn.avg_latency = (conn.avg_latency * (conn.call_count - 1) + elapsed) / conn.call_count

        return {"result": result, "latency_ms": round(elapsed * 1000, 1)}

    # ------------------------------------------------------------------
    # Pipeline management
    # ------------------------------------------------------------------

    def create_pipeline(
        self,
        name: str,
        description: str,
        steps: list[dict],
    ) -> dict[str, Any]:
        """Create a new pipeline definition."""
        if len(steps) > self.config.max_pipeline_steps:
            raise ValueError(f"Pipeline exceeds max steps ({self.config.max_pipeline_steps})")

        pid = f"pipe_{uuid.uuid4().hex[:8]}"
        step_configs = []
        for s in steps:
            step_configs.append(PipelineStepConfig(
                connector=s["connector"],
                params=s.get("params", {}),
                output_map=s.get("output_map", {}),
            ))

        pipeline = PipelineConfig(
            id=pid,
            name=name,
            description=description,
            steps=step_configs,
        )
        self._pipelines[pid] = pipeline
        logger.info(f"Pipeline created: {name} ({pid}), {len(steps)} steps")
        return {"id": pid, "name": name, "steps_count": len(steps)}

    def list_pipelines(self) -> list[dict[str, Any]]:
        return [
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "steps": [{"connector": s.connector, "output_map": s.output_map} for s in p.steps],
            }
            for p in self._pipelines.values()
        ]

    def delete_pipeline(self, pipeline_id: str) -> bool:
        return self._pipelines.pop(pipeline_id, None) is not None

    # ------------------------------------------------------------------
    # Pipeline execution
    # ------------------------------------------------------------------

    async def run_pipeline(
        self,
        pipeline_id: str,
        initial_input: dict,
    ) -> dict[str, Any]:
        """
        Execute a pipeline step by step.

        Each step calls a connector. The output of step N is mapped
        into the input of step N+1 via ``output_map``.
        """
        pipeline = self._pipelines.get(pipeline_id)
        if not pipeline:
            raise ValueError(f"Pipeline not found: {pipeline_id}")

        run_id = uuid.uuid4().hex[:10]
        t0 = time.time()
        current_data = copy.deepcopy(initial_input)
        step_results = []

        for i, step in enumerate(pipeline.steps):
            # Build arguments: static params + mapped outputs
            args = copy.deepcopy(step.params)
            for src_key, dst_key in step.output_map.items():
                if src_key in current_data:
                    val = current_data[src_key]
                    # Auto-serialize dict/list to JSON string for string params
                    if isinstance(val, (dict, list)):
                        args[dst_key] = json.dumps(val, ensure_ascii=False)
                    else:
                        args[dst_key] = val

            # Merge any remaining current_data keys not in output_map as-is
            for k, v in current_data.items():
                if k not in step.output_map and k not in args:
                    args[k] = v

            logger.debug(f"Pipeline {pipeline.name} step {i+1}/{len(pipeline.steps)}: {step.connector}")

            try:
                call_result = await self.call_connector(step.connector, args)
                result = call_result["result"]
                latency = call_result["latency_ms"]
            except Exception as e:
                step_results.append({
                    "step": i + 1,
                    "connector": step.connector,
                    "status": "error",
                    "error": str(e),
                })
                return {
                    "run_id": run_id,
                    "pipeline": pipeline.name,
                    "status": "failed",
                    "failed_at_step": i + 1,
                    "steps": step_results,
                    "total_time_ms": round((time.time() - t0) * 1000, 1),
                }

            step_results.append({
                "step": i + 1,
                "connector": step.connector,
                "status": "ok",
                "latency_ms": latency,
            })

            # Update current_data with this step's output
            if isinstance(result, dict):
                current_data.update(result)
            elif isinstance(result, str):
                current_data["text"] = result
            elif isinstance(result, list):
                current_data["items"] = result

        total_time = round((time.time() - t0) * 1000, 1)

        run_record = {
            "run_id": run_id,
            "pipeline": pipeline.name,
            "pipeline_id": pipeline_id,
            "status": "success",
            "steps": step_results,
            "output": current_data,
            "total_time_ms": total_time,
        }
        self._run_history.insert(0, run_record)
        if len(self._run_history) > 50:
            self._run_history.pop()

        return run_record

    def get_run_history(self, limit: int = 10) -> list[dict]:
        return self._run_history[:limit]

    # ------------------------------------------------------------------
    # Built-in pipelines
    # ------------------------------------------------------------------

    def register_builtin_pipelines(self):
        """Register commonly-used pipeline templates."""

        # 1. 文字 → 语音合成
        self.create_pipeline(
            name="文字转语音",
            description="输入文字，自动调用 TTS 合成语音",
            steps=[
                {"connector": "tts_generate_audio", "output_map": {}, "params": {}},
            ],
        )

        # 2. Dify 对话 → 语音播报
        self.create_pipeline(
            name="Dify智能对话+语音播报",
            description="将用户问题发给 Dify，把回答用 TTS 合成语音",
            steps=[
                {"connector": "dify_chat", "output_map": {}, "params": {}},
                {"connector": "tts_generate_audio", "output_map": {"answer": "text"}, "params": {}},
            ],
        )

        # 3. Dify 对话 → 语音 → 数字人说话
        self.create_pipeline(
            name="Dify对话+数字人播报",
            description="Dify回答 → TTS语音 → 数字人唇形动画",
            steps=[
                {"connector": "dify_chat", "output_map": {}, "params": {}},
                {"connector": "tts_generate_audio", "output_map": {"answer": "text"}, "params": {}},
                {"connector": "dh_generate_talking", "output_map": {"url": "audio_path", "answer": "text"}, "params": {}},
            ],
        )

        # 4. 文字 → 语音 → 数字人说话
        self.create_pipeline(
            name="文字驱动数字人",
            description="输入文字 → TTS合成 → 数字人说话动画",
            steps=[
                {"connector": "tts_generate_audio", "output_map": {}, "params": {}},
                {"connector": "dh_generate_talking", "output_map": {"url": "audio_path"}, "params": {}},
            ],
        )

        logger.info(f"Registered {len(self._pipelines)} built-in pipelines")
