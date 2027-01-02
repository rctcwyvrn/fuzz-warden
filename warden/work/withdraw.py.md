---
name: withdraw
---

Takes back a job, because a person does not want it.

```py-sig
def withdraw(conn: sqlite3.Connection, number: int, reason: str) -> None
```

```ensures
the job is shelved, and the reason is on record
raises ValueError, and changes nothing, for a job that is not waiting
```

```test
withdrawn: (waiting, running, unknown) => shelved, ValueError, ValueError   # tests/test_chat.py::test_withdraw
```

## Implementation

Shelved and not done: the planner may not give a shelved subject again, and `warden unshelve` brings it back if somebody changes their mind.
