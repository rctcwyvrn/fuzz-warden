---
name: merge
---

A change that the gate and the review let pass becomes what the fuzzers run, and can be taken out again.

```py-sig
def build_all(conn, config, packages: list[str], commit: str) -> None
def merge(conn, config, attempt: int, base: str, head: str) -> int
def revert(conn, config, merge: sqlite3.Row, reason: str) -> str
```

```requires
base is where the branch is, and head its child
```

```ensures
affected packages are built and registered, so the daemon changes to them with its next lease
a revert is a new commit: later changes stay, or Conflict is raised and nothing happens
the job of a reverted change waits again with the reason, or is shelved after two failures
```

```test
revert: (a later change elsewhere) => only the first is gone   # tests/test_merge.py::test_merge_and_revert
```

## Implementation

A build that fails here is logged, and the old one goes on: the gate has just built the same. After a revert the binary is mostly the one from before, and then its campaign goes on where it was. A changed harness starts from what the old one found: see `campaign/carry.py`.
