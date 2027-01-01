"""What a change does to the files of the harness repository."""

import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

PLAIN = {"100644", "000000"}  # the second: there is no such file on that side
INSTRUCTIONS = {"claude.md", "claude.local.md", "agents.md", ".claude", ".mcp.json"}


@dataclass(frozen=True)
class Changed:
    path: str
    status: str  # A, M, D or T
    mode: str  # afterwards


def changed(repository: Path, base: str, head: str) -> list[Changed]:
    """Between two commits. A renamed file is one that is gone and one that is new."""
    fields = subprocess.run(
        ["git", "-C", repository, "diff-tree", "-r", "-z", "--no-renames", "--no-commit-id", base, head],
        check=True, capture_output=True, text=True).stdout.split("\0")[:-1]
    found = []
    for meta, path in zip(fields[::2], fields[1::2], strict=True):
        _, mode, _, _, status = meta.removeprefix(":").split()
        found.append(Changed(path, status, mode))
    return found


def forbidden(change: Changed) -> str | None:
    """Why an agent may not do this, or None."""
    parts = PurePosixPath(change.path).parts
    if change.mode not in PLAIN:
        return "only plain files are allowed: no links, modules or programs"
    if any(part.lower() in INSTRUCTIONS for part in parts):
        return "a later session would take this for instructions"
    match parts:
        case ("harnesses", _, _, *_) | ("shared", _, *_) | ("patches", _, *_):
            return None
        case ("packages", name) if name.endswith(".nix"):
            return "a package cannot be removed" if change.status == "D" else None
        case ("planted", "README.md"):
            return None if change.status == "M" else "it must stay"
        case ("planted", _, name) if name.endswith(".patch"):
            return None if change.status == "A" else "planted bugs judge the harness, so they stay as they are"
    return "this file is not the agent's"


def problems(changes: list[Changed]) -> list[str]:
    if not changes:
        return ["nothing was changed"]
    return [f"{c.path}: {why}" for c in changes if (why := forbidden(c))]
