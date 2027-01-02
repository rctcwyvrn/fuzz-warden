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
    became: str
    diff: str
    files: str | None  # the commit that has the harnesses of now with this change; None if they do not go together


def _diff(source: Path, old: str, new: str) -> str:
    try:
        return shorten(git(source, "diff", "--no-ext-diff", "--no-textconv", "--no-renames", old, new))
    except UnicodeDecodeError:
        return "(it cannot be shown, as a file is not text in UTF-8)"


def _became(attempt: sqlite3.Row) -> str:
    if not attempt["finished"]:
        return (f"Its session ended before it was done: {attempt['reason']}\nSo nobody has judged the change, and it may not even build."
                " Find out first how far it got.")
    if attempt["outcome"] == "failed":
        return "It was refused, for the reason above."
    return f"It was handed in, and not refused, but this came between: {attempt['reason']}"


def earlier(source: Path, attempts: Sequence[sqlite3.Row], base: str) -> Earlier | None:
    """Of the last of [attempts]. None as well if [base] has all of it."""
    if not attempts:
        return None
    last = attempts[-1]
    became = _became(last)
    try:
        parent = git(source, "rev-parse", "--verify", f"{last['commit_id']}^")
    except subprocess.CalledProcessError:
        return None  # The harnesses were cloned anew since.
    try:
        # With its own parent as the base: if it was merged and reverted, git would think that [base] has it.
        tree = combine(source, base, last["commit_id"], base=parent)
    except Conflict:
        return Earlier(last["id"], became, _diff(source, parent, last["commit_id"]), None)
    made = commit_tree(source, tree, [base], f"The change of attempt {last['id']} once more")
    if not (files := changed(source, base, made)):
        return None
    # Every build would fail because of a file that is not the agent's.
    return Earlier(last["id"], became, _diff(source, base, made), None if problems(files) else made)


def told(change: Earlier) -> str:
    """For the task."""
    if change.files is None:
        return (f"# The change of attempt {change.attempt}\n\n{change.became} It cannot be applied to the harnesses as they are now, so the files"
                f" are without it. Take from it what is good.\n\n{change.diff}")
    return (f"# The files start with the change of attempt {change.attempt}\n\n{change.became}\n\nNothing in it is settled. If the approach is"
            " right, mend and complete it. If not, `restore` with an empty name takes all of it out, and you start anew. Hand it in"
            f" as it was only if it was not refused, or if the refusal had nothing to do with it.\n\n{change.diff}")
