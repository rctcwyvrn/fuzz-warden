---
name: budget
---

The login's limits are shared with the person whose login it is, so the loop keeps to fewer sessions than it could have.

```py-sig
def wait(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> float
```

```ensures
in any 24 hours, at most planner_sessions of the planner and worker_sessions of all other roles but the reviewer start
after the account's limit was hit, no role starts for limit_pause_minutes
```

```test
count: (8 of 8 used, the first an hour ago) => 23 hours   # tests/test_agent.py::test_budget
```

## Implementation

A review is short and cheap, and there is at most one for each developer session, so it needs no limit of its own.

Counts rows of the table sessions, so a restart does not reset it. Sessions that failed count too: they also cost something.
