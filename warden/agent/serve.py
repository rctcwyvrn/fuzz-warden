"""Serves tools to a session, as an MCP server on standard input and output."""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TextIO

from warden.agent.clock import used

LONGEST = 30_000


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict  # the JSON schema of each
    call: Callable[..., str]

    def described(self) -> dict:
        return {"name": self.name, "description": self.description,
                "inputSchema": {"type": "object", "properties": self.parameters,
                                "required": list(self.parameters), "additionalProperties": False}}


def shorten(text: str) -> str:
    if len(text) <= LONGEST:
        return text
    half = LONGEST // 2
    return f"{text[:half]}\n... {len(text) - 2 * half} characters left out ...\n{text[-half:]}"


def call(tools: dict[str, Tool], name: str, arguments: dict) -> dict:
    try:
        tool = tools[name]
        if arguments.keys() != tool.parameters.keys():
            raise ValueError(f"it takes {sorted(tool.parameters)}, and got {sorted(arguments)}")
        text, wrong = tool.call(**arguments), False
    except Exception as error:  # noqa: BLE001  The session reads it, and can do better.
        text, wrong = f"{type(error).__name__}: {error}", True
    return {"content": [{"type": "text", "text": shorten(text) + used()}], "isError": wrong}


def serve(tools: Sequence[Tool], requests: TextIO, answers: TextIO) -> None:
    """Until the input ends."""
    by_name = {tool.name: tool for tool in tools}
    for line in requests:
        request = json.loads(line)
        if "id" not in request:
            continue
        reply: dict = {"jsonrpc": "2.0", "id": request["id"]}
        params = request.get("params") or {}
        match request["method"]:
            case "initialize":
                reply["result"] = {"protocolVersion": params["protocolVersion"], "capabilities": {"tools": {}},
                                   "serverInfo": {"name": "warden", "version": "1"}}
            case "ping":
                reply["result"] = {}
            case "tools/list":
                reply["result"] = {"tools": [tool.described() for tool in tools]}
            case "tools/call":
                reply["result"] = call(by_name, params["name"], params.get("arguments") or {})
            case method:
                reply["error"] = {"code": -32601, "message": f"no method {method}"}
        print(json.dumps(reply), file=answers, flush=True)
