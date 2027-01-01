---
name: ideas
---

Ideas are not jobs: the reverse engineer knows one library, and only the planner sees what else there is to do.

```py-sig
def add(conn, package, commit, subject, goal, evidence) -> int
def waiting(conn, package: str | None = None) -> list[sqlite3.Row]
def taken(conn, idea: int, job: int) -> None
```

```ensures
an idea waits until a job takes it up, and only one job does
```

```test
plan: (a job that names an idea) => it waits no more   # tests/test_agents.py::test_plan
```

## Implementation

The commit says which harness the idea was about. Ideas do not expire with it, unlike facts: a gap mostly outlives a change elsewhere.
