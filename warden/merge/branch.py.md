---
name: branch
---

Accepted changes go to a branch of their own, which also takes in what people put on main. Nobody's checkout is touched: everything happens on git's objects.

```py-sig
class Conflict(Exception)
def tip(source: Path, branch: str) -> str | None
def contains(source: Path, newer: str, older: str) -> bool
def move(config: Config, old: str | None, new: str) -> None
def combine(source: Path, ours: str, theirs: str, base: str | None = None) -> str
def commit_tree(source: Path, tree: str, parents: list[str], message: str) -> str
def up_to_date(config: Config) -> str
```

```requires
config.agent is set; main exists
```

```ensures
main is never changed, unless it is the configured branch
the branch moves only from where it was seen
a branch that is checked out is not moved
up_to_date contains all of main, or raises Conflict and changes nothing
```

```test
branch: (main and the agent go on) => both are in; (the same lines) => Conflict   # tests/test_merge.py::test_branch
```

## Implementation

`combine` with a base is how a change is taken out: the base is the change, and the other side is what was there before it.
