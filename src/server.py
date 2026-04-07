"""
MCP Server Starter — Free Edition
A minimal MCP (Model Context Protocol) server with 2 example tools.

Built by Quartalis (https://quartalis.co.uk)
Premium version with 6 tools, Docker, and Claude integration:
https://quartalis.co.uk/store/mcp-server-kit
"""

import json
import sys
from typing import Any

# --- MCP Protocol Implementation ---

def read_message() -> dict | None:
    """Read a JSON-RPC message from stdin."""
    header = ""
    while True:
        line = sys.stdin.readline()
        if not line:
            return None
        header += line
        if line == "\r\n" or line == "\n":
            break

    content_length = 0
    for line in header.strip().split("\n"):
        if line.lower().startswith("content-length:"):
            content_length = int(line.split(":")[1].strip())

    if content_length == 0:
        return None

    content = sys.stdin.read(content_length)
    return json.loads(content)


def send_message(msg: dict) -> None:
    """Send a JSON-RPC message to stdout."""
    content = json.dumps(msg)
    header = f"Content-Length: {len(content)}\r\n\r\n"
    sys.stdout.write(header + content)
    sys.stdout.flush()


def send_result(id: Any, result: dict) -> None:
    send_message({"jsonrpc": "2.0", "id": id, "result": result})


def send_error(id: Any, code: int, message: str) -> None:
    send_message({"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}})


# --- Tool Definitions ---

TOOLS = [
    {
        "name": "calculator",
        "description": "Evaluate a mathematical expression. Supports +, -, *, /, **, and parentheses.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "The mathematical expression to evaluate (e.g., '2 + 3 * 4')"
                }
            },
            "required": ["expression"]
        }
    },
    {
        "name": "memory_store",
        "description": "Store and retrieve key-value pairs in session memory. Use action 'set' to store, 'get' to retrieve, 'list' to show all keys, 'delete' to remove.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["set", "get", "list", "delete"],
                    "description": "The action to perform"
                },
                "key": {
                    "type": "string",
                    "description": "The key to store/retrieve (not needed for 'list')"
                },
                "value": {
                    "type": "string",
                    "description": "The value to store (only needed for 'set')"
                }
            },
            "required": ["action"]
        }
    }
]

# --- Tool Implementations ---

# In-memory store for the memory tool
_memory: dict[str, str] = {}


def tool_calculator(args: dict) -> str:
    """Safely evaluate a mathematical expression."""
    expression = args.get("expression", "")

    # Only allow safe characters
    allowed = set("0123456789+-*/.(). e")
    if not all(c in allowed for c in expression):
        return f"Error: Expression contains disallowed characters. Only numbers and +-*/() are allowed."

    try:
        # Use eval with restricted builtins for safety
        result = eval(expression, {"__builtins__": {}}, {})
        return f"{expression} = {result}"
    except Exception as e:
        return f"Error evaluating expression: {e}"


def tool_memory_store(args: dict) -> str:
    """Store, retrieve, list, or delete key-value pairs."""
    action = args.get("action", "")
    key = args.get("key", "")
    value = args.get("value", "")

    if action == "set":
        if not key:
            return "Error: 'key' is required for 'set' action"
        _memory[key] = value
        return f"Stored: {key} = {value}"

    elif action == "get":
        if not key:
            return "Error: 'key' is required for 'get' action"
        if key not in _memory:
            return f"Key '{key}' not found in memory"
        return f"{key} = {_memory[key]}"

    elif action == "list":
        if not _memory:
            return "Memory is empty"
        items = [f"  {k} = {v}" for k, v in _memory.items()]
        return f"Stored keys ({len(_memory)}):\n" + "\n".join(items)

    elif action == "delete":
        if not key:
            return "Error: 'key' is required for 'delete' action"
        if key not in _memory:
            return f"Key '{key}' not found in memory"
        del _memory[key]
        return f"Deleted: {key}"

    else:
        return f"Unknown action: {action}. Use 'set', 'get', 'list', or 'delete'."


TOOL_HANDLERS = {
    "calculator": tool_calculator,
    "memory_store": tool_memory_store,
}


# --- MCP Server Loop ---

SERVER_INFO = {
    "name": "mcp-server-starter",
    "version": "1.0.0",
}

SERVER_CAPABILITIES = {
    "tools": {}
}


def handle_request(msg: dict) -> None:
    """Handle incoming JSON-RPC requests."""
    method = msg.get("method", "")
    id = msg.get("id")
    params = msg.get("params", {})

    if method == "initialize":
        send_result(id, {
            "protocolVersion": "2024-11-05",
            "serverInfo": SERVER_INFO,
            "capabilities": SERVER_CAPABILITIES,
        })

    elif method == "notifications/initialized":
        # Client acknowledged initialization — no response needed
        pass

    elif method == "tools/list":
        send_result(id, {"tools": TOOLS})

    elif method == "tools/call":
        tool_name = params.get("name", "")
        tool_args = params.get("arguments", {})

        handler = TOOL_HANDLERS.get(tool_name)
        if not handler:
            send_error(id, -32601, f"Unknown tool: {tool_name}")
            return

        try:
            result_text = handler(tool_args)
            send_result(id, {
                "content": [{"type": "text", "text": result_text}]
            })
        except Exception as e:
            send_result(id, {
                "content": [{"type": "text", "text": f"Error: {e}"}],
                "isError": True,
            })

    elif method == "ping":
        send_result(id, {})

    else:
        if id is not None:
            send_error(id, -32601, f"Method not found: {method}")


def main():
    """Run the MCP server."""
    sys.stderr.write("MCP Server Starter running (stdin/stdout)\n")
    sys.stderr.flush()

    while True:
        msg = read_message()
        if msg is None:
            break
        handle_request(msg)


if __name__ == "__main__":
    main()
