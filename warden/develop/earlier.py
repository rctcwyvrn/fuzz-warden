"""The change that an earlier attempt at the same job made, for the next one to go on from."""

import sqlite3
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from warden.agent.serve import shorten
from warden.develop.tree import git
from warden.gate.change import changed, problems
from warden.merge.branch import Conflict, combine, commit_tree


@dataclass(frozen=True)
class Earlier:
    attempt: int
    diff: str
    files: str | None  # the commit that has the harnesses of now with this change; None if they do not go together


def _diff(source: Path, old: str, new: str) -> str:
    try:
        return shorten(git(source, "diff", "--no-ext-diff", "--no-textconv", "--no-renames", old, new))
    except UnicodeDecodeError:
        return "(it cannot be shown, as a file is not text in UTF-8)"


def earlier(source: Path, failures: Sequence[sqlite3.Row], base: str) -> Earlier | None:
    """The last of [failures] that left a change. None as well if [base] has all of it."""
    last = next((f for f in reversed(failures) if f["commit_id"]), None)
    if last is None:
        return None
    try:
        parent = git(source, "rev-parse", "--verify", f"{last['commit_id']}^")
    except subprocess.CalledProcessError:
        return None  # The harnesses were cloned anew since.
    try:
        # With its own parent as the base: if it was merged and reverted, git would think that [base] has it.
        tree = combine(source, base, last["commit_id"], base=parent)
    except Conflict:
        return Earlier(last["id"], _diff(source, parent, last["commit_id"]), None)
    made = commit_tree(source, tree, [base], f"The change of attempt {last['id']} once more")
    if not (files := changed(source, base, made)):
        return None
    # Every build would fail because of a file that is not the agent's.
    return Earlier(last["id"], _diff(source, base, made), None if problems(files) else made)


def told(change: Earlier) -> str:
    """For the task."""
    if change.files is None:
        return (f"# The change of attempt {change.attempt}\n\nIt cannot be applied to the harnesses as they are now, so the files"
                f" are without it. Take from it what is good.\n\n{change.diff}")
    return (f"# The files start with the change of attempt {change.attempt}\n\nIt is not settled. If the approach is right, correct what"
            " it was refused for. If not, `restore` with an empty name takes all of it out, and you start anew. Hand it in"
            f" unchanged only if the refusal had nothing to do with it.\n\n{change.diff}")
