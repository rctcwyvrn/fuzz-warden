---
name: tree
---

An agent gets a directory with the files of a commit, and nothing of git. What it leaves there becomes a commit.

```py-sig
def git(repository: Path, *args: str, **environment: str) -> str
def export(repository: Path, commit: str, directory: Path) -> None
def commit(repository: Path, parent: str, directory: Path, message: str) -> str
```

```requires
export: directory does not exist
```

```ensures
git never reads its settings from the agent's directory, whatever is in there
every file in the directory is in the commit, also ignored ones, so that the gate sees them
no branch, index or working tree of the repository changes
```

```test
same: (export, then commit) => the tree of the commit exported   # tests/test_develop.py::test_tree
trap: (a .git with a program in its settings) => it does not run  # tests/test_develop.py::test_tree_trap
```

## Implementation

`git worktree` would put a file `.git` there. An agent that can write files could point it at settings of its own, and git runs programs that settings name. So GIT_DIR is always given, and always the real one. Variables that start with GIT_ are not passed on from warden's own environment.
