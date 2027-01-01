---
name: findings
---

The verdicts of triage. A finding about a library can describe a bug that nobody has reported, so it stays in the state directory and is shown only to whoever asks there.

```py-sig
VERDICTS = ("harness", "library", "known")
def add(conn, job, commit: str, group: int | None, verdict: str, title: str, text: str) -> int
def of(conn, package: str) -> list[sqlite3.Row]
def listing(conn, number: int | None = None) -> str
```

```requires
verdict: one of VERDICTS
```

```ensures
the event log says that there is a finding, and not what it is
```

```test
triage: (a verdict) => listed, and in full by number   # tests/test_agents.py::test_triage
```

## Implementation

A verdict "unclear" is no finding: the job fails and is tried again.
