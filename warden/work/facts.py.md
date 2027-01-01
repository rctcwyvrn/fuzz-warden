---
name: facts
---

What was measured, with the command and the commit behind it.

```py-sig
def add(conn, package: str, commit: str, text: str, command: str) -> int
def current(conn, package: str, commit: str) -> list[sqlite3.Row]
```

```requires
command: what shows the fact again
```

```ensures
current returns only what was found out on this very commit
```

```test
expires: (a fact on commit a, asked for commit b) => none   # tests/test_agent.py::test_facts_expire
```

## Implementation

A fact about an old harness is worse than none, so a new commit hides all of them. They stay in the table.
