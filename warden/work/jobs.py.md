---
name: jobs
---

The work log's list of jobs. The planner adds them, a worker takes one, and the gate's answer ends the attempt. Reasons are kept, so that the next attempt and the next plan know what did not work.

```py-sig
def transaction(conn: sqlite3.Connection)
def add(conn, kind: str, package: str, subject: str, goal: str, evidence: str, requested: bool = False) -> int | None
def begin(conn: sqlite3.Connection, without: Sequence[str] = ()) -> tuple[sqlite3.Row, int] | None
SINCE: str  # of SQL
def after_failure(conn, job: int) -> str
def undo(conn, attempt: int, reason: str) -> str
def end(conn, attempt: int, outcome: str, reason: str, commit: str | None = None) -> str
def recover(conn: sqlite3.Connection) -> int
def changes(conn: sqlite3.Connection, job: int) -> list[sqlite3.Row]
def history(conn: sqlite3.Connection, job: int) -> list[sqlite3.Row]
```

```requires
outcome: succeeded, failed or interrupted
recover: the caller holds the lock "agent", so no attempt is really running
```

```ensures
undo: a success becomes a failure with a further reason, which comes first, and counts as one
a subject that is open or shelved is not added again; one that is done may be
two failed attempts shelve a job; those before it was opened again (`reopen.py`) do not count
begin takes those that a person asked for first, and otherwise the oldest
recover leaves the sessions of the summarizer and the chat alone, which are other processes
changes has interrupted attempts too, as their commits are as good as others
an interrupted attempt does not count as failed, and the job waits again
end raises for an attempt that has ended already
```

```test
shelved: (fail, interrupt, fail) => waiting, waiting, shelved   # tests/test_agent.py::test_two_failures_shelve
recovered: (begin, recover) => waiting                          # tests/test_agent.py::test_recover
```

## Implementation

Kinds that cannot run now are left out. The planner decides what is worth adding, and it adds few, so there is no other priority than that of a person's request.

history shows failures from before a job was opened again too, with the reason that somebody gave for that.

A shelved subject stays shelved, unless a person opens it again. The planner can come back to the problem with another subject, which means with another approach.
