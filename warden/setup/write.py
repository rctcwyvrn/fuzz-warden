"""Puts models and roles into the text of a settings file, and leaves the rest and its comments as they are."""

import json
import os
import re
import tomllib

HEADER = re.compile(r"\s*\[\s*([^\[\]]+?)\s*\]\s*(#.*)?$")
CORES = re.compile(r"^(cores\s*=\s*)\[[^\]]*\]", re.MULTILINE)
LIMITS = """planner_sessions = 12  # in 24 hours
worker_sessions = 16  # in 24 hours, of all others but the reviewer
session_minutes = 60
session_usd = 10  # Claude Code counts it also on a subscription
limit_pause_minutes = 30
"""


def value(of: object) -> str:
    if isinstance(of, dict):
        return "{ " + ", ".join(f"{k} = {value(v)}" for k, v in of.items()) + " }"
    if isinstance(of, list):
        return "[" + ", ".join(map(value, of)) + "]"
    return json.dumps(of, ensure_ascii=False)


def blocks(text: str) -> list[tuple[str, list[str]]]:
    """Each table with its lines. Comments right above a header belong to it."""
    found: list[tuple[str, list[str]]] = [("", [])]
    for line in text.splitlines(keepends=True):
        if header := HEADER.match(line):
            above, lines = [], found[-1][1]
            while lines and lines[-1].startswith("#"):
                above.insert(0, lines.pop())
            found.append((header[1].replace('"', ""), above))
        found[-1][1].append(line)
    return found


def ours(name: str) -> bool:
    return name in ("agent.roles", "agent.models", "agent.opencode") or name.startswith("agent.models.")


def own_core(text: str, taken: list[int]) -> tuple[str, int]:
    """A core for the agents: one that fuzzes nothing, or else the last of those that do. Returns the text that it takes."""
    if free := sorted(os.sched_getaffinity(0) - set(taken)):
        return text, free[-1]
    if len(taken) < 2:
        raise ValueError("the agents need a core besides the only one that fuzzes")
    return CORES.sub(lambda found: f"{found[1]}{value(taken[:-1])}", text, count=1), taken[-1]


def written(text: str, models: dict[str, dict], roles: dict[str, list[str]]) -> str:
    before = tomllib.loads(text)
    kept = [(name, "".join(lines)) for name, lines in blocks(text) if not ours(name)]
    if "agent" in before:
        kept = [(name, re.sub(r"^model\s*=.*\n", "", block, flags=re.MULTILINE) if name == "agent" else block) for name, block in kept]
        new = ""
    else:
        top, core = own_core(kept[0][1], before["cores"])
        kept[0] = ("", top)
        new = f"\n# Improves the harnesses in `source`, with `warden agent`.\n[agent]\nbranch = \"agent\"\ncores = [{core}]  # not the daemon's\n{LIMITS}"
    new += "".join(f"\n[agent.models.{name}]\n" + "".join(f"{k} = {value(v)}\n" for k, v in model.items())
                   for name, model in models.items())
    new += "\n# The primary model of each agent, and then the fallback.\n[agent.roles]\n" + "".join(
        f"{role} = {value(names)}\n" for role, names in roles.items())
    after = "".join(block for _, block in kept).rstrip("\n") + "\n" + new
    # A file in an unusual form must not lose anything silently.
    now = tomllib.loads(after)
    lost = {key for key in before.keys() - {"agent", "cores"} if now.get(key) != before[key]}
    if lost or now["agent"]["models"] != models or now["agent"]["roles"] != roles:
        raise ValueError(f"cannot change this file without harm to {', '.join(sorted(lost)) or '[agent]'}")
    return after
