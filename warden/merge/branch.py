"""The branch that the agent's accepted changes go to."""

import subprocess
from pathlib import Path

from warden.config import Config
from warden.develop.tree import WHO, git


class Conflict(Exception):
    """Two changes touch the same lines."""


def tip(source: Path, branch: str) -> str | None:
    done = subprocess.run(["git", "-C", source, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}^{{commit}}"],
                          check=False, capture_output=True, text=True)
    return done.stdout.strip() or None


def contains(source: Path, newer: str, older: str) -> bool:
    return subprocess.run(["git", "-C", source, "merge-base", "--is-ancestor", older, newer], check=False).returncode == 0


def move(config: Config, old: str | None, new: str) -> None:
    """Fails if the branch is not at [old] any more, or if somebody has it checked out: their files would not follow."""
    branch = config.agent.branch
    if f"branch refs/heads/{branch}\n" in git(config.source, "worktree", "list", "--porcelain") + "\n":
        raise RuntimeError(f"the branch {branch} is checked out somewhere in {config.source}")
    git(config.source, "update-ref", f"refs/heads/{branch}", new, old or "0" * 40)


def combine(source: Path, ours: str, theirs: str, base: str | None = None) -> str:
    """The tree with the changes of both since [base], without touching any files."""
    done = subprocess.run(["git", "-C", source, "merge-tree", "--write-tree", "--name-only", "--no-messages",
                           *(["--merge-base", base] if base else []), ours, theirs],
                          check=False, capture_output=True, text=True)
    first, *files = done.stdout.splitlines() or [""]
    if done.returncode == 1:
        raise Conflict(", ".join(files))
    if done.returncode:
        raise RuntimeError(f"git merge-tree: {done.stderr.strip()}")
    return first


def commit_tree(source: Path, tree: str, parents: list[str], message: str) -> str:
    return git(source, "commit-tree", tree, *(part for p in parents for part in ("-p", p)), "-m", message, **WHO)


def up_to_date(config: Config) -> str:
    """The agent's branch, with what people have put on main since. Raises Conflict if that does not fit."""
    source, main = config.source, git(config.source, "rev-parse", "--verify", "refs/heads/main^{commit}")
    mine = tip(source, config.agent.branch)
    if mine and contains(source, mine, main):
        return mine
    if mine is None or contains(source, main, mine):
        new = main
    else:
        new = commit_tree(source, combine(source, mine, main), [mine, main], f"Merge main into {config.agent.branch}")
    move(config, mine, new)
    return new
