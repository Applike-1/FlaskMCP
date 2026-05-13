"""
Dify Service — HTTP client for Dify backend API.

Wraps Dify's REST API (Chat / Completion / Workflow / File upload)
into async methods that the plugin layer exposes as MCP tools.

Dify API docs: https://docs.dify.ai/
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator, Optional

import httpx
from loguru import logger

from flask_mcp.plugins.dify.config import DifyConfig


class DifyService:
    """
    Stateless HTTP client for a Dify instance.

    All methods are async and return parsed JSON dicts.
    """

    def __init__(self, config: DifyConfig):
        self.config = config

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _headers(self, api_key: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    def _url(self, path: str) -> str:
        base = self.config.base_url.rstrip("/")
        return f"{base}/v1{path}"

    async def _post(self, path: str, api_key: str, payload: dict) -> dict:
        """Fire a POST request and return parsed JSON."""
        async with httpx.AsyncClient(timeout=self.config.timeout) as client:
            resp = await client.post(
                self._url(path),
                headers=self._headers(api_key),
                json=payload,
            )
            resp.raise_for_status()
            return resp.json()

    async def _get(self, path: str, api_key: str, params: Optional[dict] = None) -> dict:
        async with httpx.AsyncClient(timeout=self.config.timeout) as client:
            resp = await client.get(
                self._url(path),
                headers=self._headers(api_key),
                params=params,
            )
            resp.raise_for_status()
            return resp.json()

    # ------------------------------------------------------------------
    # Chat (对话型应用)
    # ------------------------------------------------------------------

    async def chat(
        self,
        query: str,
        user: str = "",
        conversation_id: str = "",
        inputs: Optional[dict] = None,
        files: Optional[list] = None,
    ) -> dict[str, Any]:
        """
        Send a message to a Dify Chat app (blocking mode).

        Returns the full Dify response dict including ``answer``,
        ``conversation_id``, ``message_id``, ``metadata``, etc.
        """
        user = user or self.config.default_user
        payload: dict[str, Any] = {
            "inputs": inputs or {},
            "query": query,
            "response_mode": "blocking",
            "user": user,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id
        if files:
            payload["files"] = files

        api_key = self.config.get_chat_key()
        if not api_key:
            raise ValueError("Dify chat_api_key (or api_key) is not configured")

        data = await self._post("/chat-messages", api_key, payload)
        logger.debug(f"Dify chat response: msg_id={data.get('message_id')}")
        return {
            "answer": data.get("answer", ""),
            "conversation_id": data.get("conversation_id", ""),
            "message_id": data.get("message_id", ""),
            "metadata": data.get("metadata", {}),
        }

    # ------------------------------------------------------------------
    # Completion (文本生成型应用)
    # ------------------------------------------------------------------

    async def completion(
        self,
        inputs: dict,
        user: str = "",
        files: Optional[list] = None,
    ) -> dict[str, Any]:
        """
        Call a Dify Completion app (blocking mode).
        """
        user = user or self.config.default_user
        payload: dict[str, Any] = {
            "inputs": inputs,
            "response_mode": "blocking",
            "user": user,
        }
        if files:
            payload["files"] = files

        api_key = self.config.get_completion_key()
        if not api_key:
            raise ValueError("Dify completion_api_key (or api_key) is not configured")

        data = await self._post("/completion-messages", api_key, payload)
        return {
            "answer": data.get("answer", ""),
            "message_id": data.get("message_id", ""),
            "metadata": data.get("metadata", {}),
        }

    # ------------------------------------------------------------------
    # Workflow (工作流型应用)
    # ------------------------------------------------------------------

    async def run_workflow(
        self,
        inputs: dict,
        user: str = "",
        files: Optional[list] = None,
    ) -> dict[str, Any]:
        """
        Run a Dify Workflow (blocking mode).
        """
        user = user or self.config.default_user
        payload: dict[str, Any] = {
            "inputs": inputs,
            "response_mode": "blocking",
            "user": user,
        }
        if files:
            payload["files"] = files

        api_key = self.config.get_workflow_key()
        if not api_key:
            raise ValueError("Dify workflow_api_key (or api_key) is not configured")

        data = await self._post("/workflows/run", api_key, payload)
        return {
            "workflow_run_id": data.get("workflow_run_id", ""),
            "task_id": data.get("task_id", ""),
            "status": data.get("data", {}).get("status", ""),
            "outputs": data.get("data", {}).get("outputs", {}),
            "elapsed_time": data.get("data", {}).get("elapsed_time", 0),
            "total_tokens": data.get("data", {}).get("total_tokens", 0),
        }

    # ------------------------------------------------------------------
    # Conversations (会话管理)
    # ------------------------------------------------------------------

    async def list_conversations(
        self,
        user: str = "",
        limit: int = 20,
        first_id: str = "",
    ) -> dict[str, Any]:
        user = user or self.config.default_user
        params: dict[str, Any] = {"user": user, "limit": limit}
        if first_id:
            params["first_id"] = first_id
        api_key = self.config.get_chat_key()
        if not api_key:
            raise ValueError("Dify chat_api_key (or api_key) is not configured")
        return await self._get("/conversations", api_key, params)

    async def get_conversation_messages(
        self,
        conversation_id: str,
        user: str = "",
        limit: int = 20,
        first_id: str = "",
    ) -> dict[str, Any]:
        user = user or self.config.default_user
        params: dict[str, Any] = {
            "user": user,
            "conversation_id": conversation_id,
            "limit": limit,
        }
        if first_id:
            params["first_id"] = first_id
        api_key = self.config.get_chat_key()
        return await self._get("/messages", api_key, params)

    # ------------------------------------------------------------------
    # App info
    # ------------------------------------------------------------------

    async def get_app_info(self, api_key: str = "") -> dict[str, Any]:
        """Get application parameters / meta."""
        api_key = api_key or self.config.get_chat_key() or self.config.api_key
        if not api_key:
            raise ValueError("No Dify api_key configured")
        return await self._get("/parameters", api_key)

    # ------------------------------------------------------------------
    # Feedback
    # ------------------------------------------------------------------

    async def feedback(
        self,
        message_id: str,
        rating: str = "like",
        user: str = "",
    ) -> dict[str, Any]:
        user = user or self.config.default_user
        api_key = self.config.get_chat_key() or self.config.api_key
        payload = {"rating": rating, "user": user}
        return await self._post(f"/messages/{message_id}/feedbacks", api_key, payload)
