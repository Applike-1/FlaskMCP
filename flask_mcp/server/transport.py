"""
Transport layer implementations for MCP protocol over Flask.

Supports:
- SSE (Server-Sent Events) transport
- Streamable HTTP transport
- JSON-RPC message handling
"""

from __future__ import annotations

import json
import queue
import threading
import uuid
from typing import Any, Optional

from flask import Response, request
from loguru import logger


class JSONRPCMessage:
    """JSON-RPC 2.0 message helper."""

    @staticmethod
    def request(method: str, params: Any = None, id: Optional[str] = None) -> dict:
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if id is not None:
            msg["id"] = id
        return msg

    @staticmethod
    def response(result: Any, id: str) -> dict:
        return {"jsonrpc": "2.0", "result": result, "id": id}

    @staticmethod
    def error(code: int, message: str, id: Optional[str] = None, data: Any = None) -> dict:
        err = {"jsonrpc": "2.0", "error": {"code": code, "message": message}, "id": id}
        if data is not None:
            err["error"]["data"] = data
        return err


class SSETransport:
    """
    Server-Sent Events transport for MCP.

    Provides a long-lived SSE connection for server-to-client notifications,
    and a POST endpoint for client-to-server requests.
    """

    def __init__(self):
        self._clients: dict[str, queue.Queue] = {}
        self._lock = threading.Lock()

    def create_session(self) -> str:
        """Create a new SSE session."""
        session_id = str(uuid.uuid4())
        with self._lock:
            self._clients[session_id] = queue.Queue()
        logger.debug(f"SSE session created: {session_id}")
        return session_id

    def close_session(self, session_id: str):
        """Close an SSE session."""
        with self._lock:
            self._clients.pop(session_id, None)
        logger.debug(f"SSE session closed: {session_id}")

    def send_event(self, session_id: str, event: str, data: Any):
        """Send an event to a specific SSE client."""
        with self._lock:
            q = self._clients.get(session_id)
        if q:
            q.put({"event": event, "data": json.dumps(data) if not isinstance(data, str) else data})

    def broadcast(self, event: str, data: Any):
        """Broadcast an event to all SSE clients."""
        with self._lock:
            session_ids = list(self._clients.keys())
        for sid in session_ids:
            self.send_event(sid, event, data)

    def stream(self, session_id: str):
        """Generate SSE stream for a client."""

        def event_stream():
            q = self._clients.get(session_id)
            if not q:
                return
            try:
                # Send initial endpoint event
                yield f"event: endpoint\ndata: /mcp/message?session_id={session_id}\n\n"
                while True:
                    try:
                        msg = q.get(timeout=30)
                        event_type = msg.get("event", "message")
                        data = msg.get("data", "")
                        yield f"event: {event_type}\ndata: {data}\n\n"
                    except queue.Empty:
                        # Send keepalive
                        yield ": keepalive\n\n"
            except GeneratorExit:
                self.close_session(session_id)

        return Response(
            event_stream(),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )


class StreamableHTTPTransport:
    """
    Streamable HTTP transport for MCP.

    Each request/response is a single HTTP POST with JSON body.
    Supports both JSON and SSE response formats.
    """

    def __init__(self, json_response: bool = True):
        self.json_response = json_response

    def handle_request(self, data: dict, handler_fn) -> Response:
        """Handle an incoming JSON-RPC request."""
        try:
            result = handler_fn(data)
            if self.json_response:
                return Response(
                    json.dumps(result),
                    mimetype="application/json",
                    headers={"Content-Type": "application/json"},
                )
            else:
                # SSE response format
                def sse_stream():
                    yield f"event: message\ndata: {json.dumps(result)}\n\n"

                return Response(
                    sse_stream(),
                    mimetype="text/event-stream",
                    headers={
                        "Cache-Control": "no-cache",
                        "Connection": "keep-alive",
                    },
                )
        except Exception as e:
            logger.error(f"Transport error: {e}")
            error_resp = JSONRPCMessage.error(-32603, str(e), data.get("id"))
            return Response(
                json.dumps(error_resp),
                mimetype="application/json",
                status=500,
            )
