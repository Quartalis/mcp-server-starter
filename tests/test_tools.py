"""Tests for the MCP server tools."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from server import tool_calculator, tool_memory_store, _memory


def test_calculator_basic():
    assert "= 5" in tool_calculator({"expression": "2 + 3"})
    assert "= 20" in tool_calculator({"expression": "4 * 5"})
    assert "= 2.5" in tool_calculator({"expression": "5 / 2"})


def test_calculator_complex():
    assert "= 14" in tool_calculator({"expression": "(2 + 5) * 2"})
    assert "= 8" in tool_calculator({"expression": "2 ** 3"})


def test_calculator_rejects_unsafe():
    result = tool_calculator({"expression": "__import__('os')"})
    assert "Error" in result or "disallowed" in result


def test_memory_set_and_get():
    _memory.clear()
    result = tool_memory_store({"action": "set", "key": "name", "value": "test"})
    assert "Stored" in result

    result = tool_memory_store({"action": "get", "key": "name"})
    assert "test" in result


def test_memory_list():
    _memory.clear()
    tool_memory_store({"action": "set", "key": "a", "value": "1"})
    tool_memory_store({"action": "set", "key": "b", "value": "2"})
    result = tool_memory_store({"action": "list"})
    assert "a" in result
    assert "b" in result


def test_memory_delete():
    _memory.clear()
    tool_memory_store({"action": "set", "key": "temp", "value": "val"})
    result = tool_memory_store({"action": "delete", "key": "temp"})
    assert "Deleted" in result
    result = tool_memory_store({"action": "get", "key": "temp"})
    assert "not found" in result


def test_memory_empty_list():
    _memory.clear()
    result = tool_memory_store({"action": "list"})
    assert "empty" in result


if __name__ == "__main__":
    test_calculator_basic()
    test_calculator_complex()
    test_calculator_rejects_unsafe()
    test_memory_set_and_get()
    test_memory_list()
    test_memory_delete()
    test_memory_empty_list()
    print("All tests passed!")
