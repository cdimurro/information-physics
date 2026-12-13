"""Minimal JSON-RPC 2.0 framing over stdio, with no third-party dependency.

This is the transport layer used when no MCP SDK is installed. It implements
only what the server needs: line-delimited JSON messages, standard error codes
and request/response correlation.
"""

from __future__ import annotations

import json
import sys
from typing import IO, Any, Dict, Optional

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

MCP_PROTOCOL_VERSION = "2024-11-05"


class JsonRpcError(Exception):
    """A JSON-RPC level failure with a protocol error code."""

    def __init__(self, code: int, message: str, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data


def success_response(request_id: Any, result: Any) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def error_response(request_id: Any, code: int, message: str, data: Any = None) -> Dict[str, Any]:
    error: Dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


def parse_message(raw: str) -> Dict[str, Any]:
    """Parse one JSON-RPC message, rejecting anything that is not an object."""
    try:
        message = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise JsonRpcError(PARSE_ERROR, f"invalid JSON: {exc.msg}") from exc
    if not isinstance(message, dict):
        raise JsonRpcError(INVALID_REQUEST, "JSON-RPC message must be an object")
    if message.get("jsonrpc") != "2.0":
        raise JsonRpcError(INVALID_REQUEST, "jsonrpc must be '2.0'")
    if "method" not in message and "result" not in message and "error" not in message:
        raise JsonRpcError(INVALID_REQUEST, "message needs a method, result or error")
    return message


def read_message(stream: IO[str]) -> Optional[str]:
    """Read the next non-empty line, or ``None`` at end of stream."""
    for line in stream:
        stripped = line.strip()
        if stripped:
            return stripped
    return None


def write_message(stream: IO[str], message: Dict[str, Any]) -> None:
    stream.write(json.dumps(message, sort_keys=True, separators=(",", ":")) + "\n")
    stream.flush()


def serve_stdio(handler: Any, stdin: IO[str] = None, stdout: IO[str] = None) -> int:
    """Pump line-delimited requests through ``handler`` until EOF."""
    source = stdin if stdin is not None else sys.stdin
    sink = stdout if stdout is not None else sys.stdout
    while True:
        raw = read_message(source)
        if raw is None:
            return 0
        try:
            request = parse_message(raw)
        except JsonRpcError as exc:
            write_message(sink, error_response(None, exc.code, exc.message))
            continue
        if "method" not in request:
            # Responses from the client are not expected in this single-direction loop.
            continue
        request_id = request.get("id")
        try:
            result = handler(request["method"], request.get("params") or {})
        except JsonRpcError as exc:
            write_message(sink, error_response(request_id, exc.code, exc.message, exc.data))
            continue
        except Exception as exc:  # noqa: BLE001 - every failure must become a JSON-RPC error
            write_message(sink, error_response(request_id, INTERNAL_ERROR, str(exc)))
            continue
        if request_id is None:
            # Notification: no response is ever written.
            continue
        write_message(sink, success_response(request_id, result))
