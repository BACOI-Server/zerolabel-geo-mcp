"""Minimal, dependency-free MCP server core (JSON-RPC 2.0 over stdio or HTTP).

Implements the slice of the Model Context Protocol that tool-using clients need:
initialize, notifications/initialized, ping, tools/list, tools/call, plus the
logging and resource/prompt capability refusals a client may probe.
"""

from __future__ import annotations

import json
import sys

from . import catalog, tools

SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
DEFAULT_PROTOCOL_VERSION = "2025-06-18"

INSTRUCTIONS = (
    "ZeroLabel GEO tools, free and offline-first. "
    "geo_audit_score scores a local business's AI-search readiness out of 100 (10-item rubric, "
    "reads the public site for JSON-LD, robots.txt rules, FAQ text and llms.txt). "
    "generate_geo_files produces a Schema.org JSON-LD block and an llms.txt draft. "
    "zerolabel_blind_rubric turns 2-8 AI answers into an anonymised, weighted comparison kit. "
    "No API keys are needed and nothing is sent anywhere except the public URL you name."
)

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


def _result(request_id, result):
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id, code, message, data=None):
    payload = {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}
    if data is not None:
        payload["error"]["data"] = data
    return payload


def server_info() -> dict:
    return {"name": catalog.SERVER_NAME, "title": "ZeroLabel GEO MCP",
            "version": catalog.VERSION,
            "websiteUrl": catalog.REPO_URL}


def initialize(params: dict) -> dict:
    requested = (params or {}).get("protocolVersion")
    version = requested if requested in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
    return {
        "protocolVersion": version,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": server_info(),
        "instructions": INSTRUCTIONS,
    }


def list_tools() -> dict:
    return {"tools": [tools.public_tool(tool) for tool in tools.TOOLS]}


def call_tool(params: dict) -> dict:
    name = (params or {}).get("name")
    arguments = (params or {}).get("arguments") or {}
    if not isinstance(name, str) or not name:
        raise RpcError(INVALID_PARAMS, "params.name is required")
    if not isinstance(arguments, dict):
        raise RpcError(INVALID_PARAMS, "params.arguments must be an object")
    tool = tools.TOOL_BY_NAME.get(name)
    if tool is None:
        raise RpcError(INVALID_PARAMS, "unknown tool: %s" % name,
                       {"available": sorted(tools.TOOL_BY_NAME)})
    return tool["handler"](arguments)


class RpcError(Exception):
    def __init__(self, code, message, data=None):
        Exception.__init__(self, message)
        self.code = code
        self.message = message
        self.data = data


def handle(message):
    """Handle one decoded JSON-RPC message. Returns a response dict, or None for notifications."""
    if not isinstance(message, dict):
        return _error(None, INVALID_REQUEST, "message must be a JSON object")
    if message.get("jsonrpc") != "2.0":
        return _error(message.get("id"), INVALID_REQUEST, 'jsonrpc must be "2.0"')
    method = message.get("method")
    request_id = message.get("id")
    is_notification = "id" not in message

    if not isinstance(method, str):
        if is_notification:
            return None
        return _error(request_id, INVALID_REQUEST, "method is required")

    if is_notification:
        # notifications/initialized, notifications/cancelled, ... need no answer.
        return None

    try:
        if method == "initialize":
            return _result(request_id, initialize(message.get("params") or {}))
        if method == "ping":
            return _result(request_id, {})
        if method == "tools/list":
            return _result(request_id, list_tools())
        if method == "tools/call":
            return _result(request_id, call_tool(message.get("params") or {}))
        if method in ("resources/list", "resources/templates/list", "prompts/list"):
            raise RpcError(METHOD_NOT_FOUND, "this server does not expose %s" % method)
        raise RpcError(METHOD_NOT_FOUND, "unknown method: %s" % method)
    except RpcError as exc:
        return _error(request_id, exc.code, exc.message, exc.data)
    except Exception as exc:  # a tool bug must not kill the session
        log("tool error in %s: %s: %s" % (method, type(exc).__name__, exc))
        return _error(request_id, INTERNAL_ERROR, "%s: %s" % (type(exc).__name__, exc))


def log(message: str) -> None:
    """Logs go to stderr: stdout carries the protocol."""
    try:
        sys.stderr.write("[zerolabel-geo] %s\n" % message)
        sys.stderr.flush()
    except Exception:
        pass


def handle_line(line: str):
    """Decode one line of transport input and return the JSON text to send back."""
    line = line.strip()
    if not line:
        return None
    try:
        message = json.loads(line)
    except ValueError as exc:
        return json.dumps(_error(None, PARSE_ERROR, "invalid JSON: %s" % exc))
    if isinstance(message, list):
        # Batches are gone from the current spec but older clients may still send them.
        responses = [item for item in (handle(entry) for entry in message) if item is not None]
        return json.dumps(responses) if responses else None
    response = handle(message)
    return json.dumps(response, ensure_ascii=False) if response is not None else None
