"""The files that an agent works on, and the commits that are made from them."""

import os
import subprocess
import tempfile
from pathlib import Path

WHO = {f"GIT_{role}_{what}": value for role in ("AUTHOR", "COMMITTER")
       for what, value in (("NAME", "fuzz-warden"), ("EMAIL", "fuzz-warden@localhost"))}


def git(repository: Path, *args: str, **environment: str) -> str:
    return subprocess.run(
        ["git", "-C", repository, *args], check=True, capture_output=True, text=True,
        env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | WHO | environment).stdout.strip()


def export(repository: Path, commit: str, directory: Path) -> None:
    """Into a new directory."""
    directory.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as work:
        index = {"GIT_INDEX_FILE": f"{work}/index"}
        git(repository, "read-tree", commit, **index)
        git(repository, "checkout-index", "--all", f"--prefix={directory.resolve()}/", **index)


def commit(repository: Path, parent: str, directory: Path, message: str) -> str:
    """Of all files in the directory. On no branch."""
    common = Path(git(repository, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    with tempfile.TemporaryDirectory() as work:
        place = {"GIT_DIR": str(common), "GIT_WORK_TREE": str(directory.resolve()), "GIT_INDEX_FILE": f"{work}/index"}
        git(directory, "read-tree", parent, **place)
        git(directory, "add", "--all", "--force", ".", **place)
        tree = git(directory, "write-tree", **place)
        return git(directory, "commit-tree", tree, "-p", parent, "-m", message, **place)
