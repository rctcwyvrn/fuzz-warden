---
name: budget
---

The limits of a login are shared with the person whose login it is, so the loop keeps to fewer sessions than it could have.

```py-sig
COUNTED: str  # a condition of SQL
def used(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> tuple[int, int]
def full(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> float
def wait(conn: sqlite3.Connection, agent: Agent, role: str, now: float) -> float
```

```ensures
in any 24 hours, at most planner_sessions of the planner and worker_sessions of all other roles but the reviewer, the summarizer and the chat start
no role starts while all of its models rest; "worker" waits for whichever can start first
sessions from before a reset (`window.py`) are not counted
sessions that a limit ended before they cost anything are not counted
```

```test
count: (8 of 8 used, the first an hour ago) => 23 hours   # tests/test_agent.py::test_budget
```

## Implementation

`used` and `full` are parts of it, for the tui: how many sessions there were and may be, and the seconds until one more may start, whatever the models do. They are not for reviewers either.

The summarizer has limits of its own: `summarize/due.py`. The chat has none for a day but the dollars of its model, as a person starts each session.

A review is short and cheap, and there is at most one for each developer session, so it needs no limit of its own.

Counts rows of the table sessions, so a restart does not reset it. Sessions that failed count too: they also cost something.
