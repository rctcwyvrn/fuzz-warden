"""The OpenCode configuration and command line of a session."""

import json
import secrets
import sys

from warden.agent.relay import CLIENT
from warden.config import OpenCode

PRICES = {"deepseek-v4-1-flash": {"input": 0.6, "output": 1.45, "cache": {"read": 0.01, "write": 0}}}


def document(session, settings: OpenCode, minutes: float) -> tuple[dict, str, str, str]:
    """The managed config, the provider, the agent and the MCP server name, all for this session only."""
    token = secrets.token_hex(4)
    provider, agent = f"tinfoil{token}", f"warden{token}"
    server = f"warden{token}"
    model = f"{provider}/{settings.model}"
    tools = [f"{server}_{name}" for name in session.tools]
    also = [str(path.resolve()) for path in session.also]

    permissions = [
        {"action": "*", "resource": "*", "effect": "deny"},
        {"action": "read", "resource": "*", "effect": "allow"},
        {"action": "glob", "resource": "*", "effect": "allow"},
        {"action": "grep", "resource": "*", "effect": "allow"},
        {"action": "external_directory", "resource": "*", "effect": "deny"},
    ]
    if session.writes:
        permissions.append({"action": "edit", "resource": "*", "effect": "allow"})
    for path in also:
        permissions.append({"action": "external_directory", "resource": f"{path}/*", "effect": "allow"})
    for tool in tools:
        permissions.append({"action": tool, "resource": "*", "effect": "allow"})

    policies = [
        {"action": "provider.use", "resource": "*", "effect": "deny"},
        {"action": "provider.use", "resource": provider, "effect": "allow"},
        {"action": "integration.use", "resource": "*", "effect": "deny"},
        # The provider's key is an integration too. Without this, OpenCode says "Model unavailable".
        {"action": "integration.use", "resource": provider, "effect": "allow"},
        {"action": "websearch.use", "resource": "*", "effect": "deny"},
        {"action": "plugin.use", "resource": "*", "effect": "deny"},
        {"action": "skill.use", "resource": "*", "effect": "deny"},
        {"action": "mcp.use", "resource": "*", "effect": "deny"},
        {"action": "tool.use", "resource": "*", "effect": "deny"},
        {"action": "tool.use", "resource": "read:*", "effect": "allow"},
        {"action": "tool.use", "resource": "glob:*", "effect": "allow"},
        {"action": "tool.use", "resource": "grep:*", "effect": "allow"},
        {"action": "tool.use", "resource": "external_directory:*", "effect": "allow"},
    ]
    if session.writes:
        policies.append({"action": "tool.use", "resource": "edit:*", "effect": "allow"})
    if session.server:
        policies.append({"action": "mcp.use", "resource": server, "effect": "allow"})
        for tool in tools:
            policies.append({"action": "tool.use", "resource": f"{tool}:*", "effect": "allow"})

    if settings.model not in PRICES:
        raise ValueError(f"no price of {settings.model} is known, so no limit on its cost would hold")
    model_settings = {"name": settings.model, "capabilities": {"tools": True}, "cost": PRICES[settings.model]}
    answer = ("\n\n# Answer format\n\nWhen you are done, reply with one JSON object and nothing else.\n"
              "It must fit this JSON schema:\n\n" + json.dumps(session.schema))
    config = {
        "$schema": "https://opencode.ai/config.json",
        "model": model,
        "default_agent": agent,
        "update": "disable",
        "share": "disabled",
        "automations": False,
        "snapshots": False,
        "providers": {provider: {
            "name": "Tinfoil",
            "package": "@opencode/ai/providers/openai-compatible",
            "env": ["TINFOIL_API_KEY"],
            "settings": {"baseURL": settings.base_url},
            "models": {settings.model: model_settings},
        }},
        "policies": policies,
        "agents": {agent: {
            "mode": "primary",
            "description": "warden",
            "model": model,
            "system": session.system + answer,
            "permissions": permissions,
        }},
    }
    if session.server:
        config["mcp"] = {"servers": {server: {
            "type": "local",
            "command": [sys.executable, "-P", "-c", CLIENT, server],
            "codemode": False,
            "timeout": {"execution": max(1000, int(minutes * 60_000))},
        }}}
    return config, provider, agent, server


def arguments(program: str, settings: OpenCode, provider: str, agent: str) -> list[str]:
    return [program, "run", "--standalone", "--format", "json", "--archived",
            "--model", f"{provider}/{settings.model}", "--agent", agent]
