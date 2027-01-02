---
name: due
---

A summary follows every attempt of an agent, and otherwise comes at regular times, so that it also tells of agents that do nothing.

```py-sig
RETRY_MINUTES: int
def latest(conn: sqlite3.Connection) -> sqlite3.Row | None
def due(conn: sqlite3.Connection, agent: Agent, now: float) -> str | None
```

```requires
agent.summary is set
```

```ensures
None while the model rests, or if [sessions] have started in 24 hours, since the last reset
None for RETRY_MINUTES after a session without a summary
the time alone is no reason if nothing was recorded since the last one
```

```test
due: (none, failed, fresh, an hour with and without events, an attempt, too many) => a reason or None   # tests/test_summarize.py::test_due
```

## Implementation

The time of a summary is when its facts were read, not when it was done. What happens while the model works is news for the next one.

`session_ended` has no role in its payload, so none of them count as news; an attempt that ends counts by itself.
