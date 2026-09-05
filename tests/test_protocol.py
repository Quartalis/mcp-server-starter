"""Tests for the JSON-RPC / MCP protocol layer (handle_request, framing)."""

import io
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import server  # noqa: E402
from server import handle_request, read_message, _memory  # noqa: E402


def _call(monkeypatch, msg: dict) -> dict | None:
    """Run handle_request and return the single framed response, or None if nothing was sent."""
    buf = io.StringIO()
    monkeypatch.setattr(sys, "stdout", buf)
    handle_request(msg)
    raw = buf.getvalue()
    if not raw:
        return None
    header, _, body = raw.partition("\r\n\r\n")
    assert header.startswith("Content-Length: ")
    assert int(header.split(":")[1]) == len(body)
    return json.loads(body)


def test_initialize(monkeypatch):
    resp = _call(monkeypatch, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert resp["id"] == 1
    assert resp["result"]["protocolVersion"] == "2024-11-05"
    assert resp["result"]["serverInfo"]["name"] == "mcp-server-starter"
    assert "tools" in resp["result"]["capabilities"]


def test_initialized_notification_sends_nothing(monkeypatch):
    resp = _call(monkeypatch, {"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert resp is None


def test_tools_list(monkeypatch):
    resp = _call(monkeypatch, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = {t["name"] for t in resp["result"]["tools"]}
    assert names == {"calculator", "memory_store"}
    for tool in resp["result"]["tools"]:
        assert tool["inputSchema"]["type"] == "object"


def test_tools_call_calculator(monkeypatch):
    resp = _call(monkeypatch, {
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "calculator", "arguments": {"expression": "6 * 7"}},
    })
    content = resp["result"]["content"]
    assert content[0]["type"] == "text"
    assert "= 42" in content[0]["text"]
    assert "isError" not in resp["result"]


def test_tools_call_memory_roundtrip(monkeypatch):
    _memory.clear()
    _call(monkeypatch, {
        "jsonrpc": "2.0", "id": 4, "method": "tools/call",
        "params": {"name": "memory_store", "arguments": {"action": "set", "key": "k", "value": "v"}},
    })
    resp = _call(monkeypatch, {
        "jsonrpc": "2.0", "id": 5, "method": "tools/call",
        "params": {"name": "memory_store", "arguments": {"action": "get", "key": "k"}},
    })
    assert "k = v" in resp["result"]["content"][0]["text"]


def test_tools_call_unknown_tool(monkeypatch):
    resp = _call(monkeypatch, {
        "jsonrpc": "2.0", "id": 6, "method": "tools/call",
        "params": {"name": "nope", "arguments": {}},
    })
    assert resp["error"]["code"] == -32601
    assert "Unknown tool" in resp["error"]["message"]


def test_tools_call_handler_exception_is_reported(monkeypatch):
    def boom(_args):
        raise RuntimeError("kaboom")

    monkeypatch.setitem(server.TOOL_HANDLERS, "boom", boom)
    resp = _call(monkeypatch, {
        "jsonrpc": "2.0", "id": 7, "method": "tools/call",
        "params": {"name": "boom", "arguments": {}},
    })
    assert resp["result"]["isError"] is True
    assert "kaboom" in resp["result"]["content"][0]["text"]


def test_ping(monkeypatch):
    resp = _call(monkeypatch, {"jsonrpc": "2.0", "id": 8, "method": "ping"})
    assert resp == {"jsonrpc": "2.0", "id": 8, "result": {}}


def test_unknown_method(monkeypatch):
    resp = _call(monkeypatch, {"jsonrpc": "2.0", "id": 9, "method": "does/not/exist"})
    assert resp["error"]["code"] == -32601


def test_unknown_notification_sends_nothing(monkeypatch):
    resp = _call(monkeypatch, {"jsonrpc": "2.0", "method": "does/not/exist"})
    assert resp is None


@pytest.mark.parametrize("newline", ["\r\n", "\n"])
def test_read_message_parses_content_length_framing(monkeypatch, newline):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"})
    raw = f"Content-Length: {len(body)}{newline}{newline}{body}"
    monkeypatch.setattr(sys, "stdin", io.StringIO(raw))
    assert read_message() == json.loads(body)


def test_read_message_returns_none_on_eof(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert read_message() is None
