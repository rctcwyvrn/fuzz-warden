---
name: reopen
---

Two failures shelve a job, also if the tools were broken or the gate was wrong. A person who has mended that can open it again.

```py-sig
def reopen(conn: sqlite3.Connection, numbers: Sequence[int], reason: str) -> None
```

```requires
reason: for whoever tries next, so what was wrong and is not any more
```

```ensures
all of the jobs wait again, or none has changed and there is a ValueError: one is not there, not shelved, or has an open twin
earlier failures do not count any more, neither for shelving nor for the choice of the model
no attempt is changed or removed
```

```test
again: (fail, fail, reopen, fail, fail) => shelved, waiting, waiting, shelved   # tests/test_reopen.py::test_two_more_failures
none: (a shelved one with one that is done) => ValueError, both as before   # tests/test_reopen.py::test_all_or_none
```

## Implementation

`reopenings` names the last attempt before it, and what is later counts (`jobs.SINCE`). So the attempts stay a true record.

It takes no lock: a loop that runs sees the job when it looks for the next one. No agent can do this, as their own failures would be the first thing to go.
