---
name: group
---

A group stands for one likely cause. Triage gets groups, never single crashes.

```py-sig
def group_for(conn: sqlite3.Connection, state: Path, key: str, verdict: Verdict) -> int
def add(conn: sqlite3.Connection, state: Path, item: Saved, verdict: Verdict) -> None
def groups(conn: sqlite3.Connection) -> list[sqlite3.Row]
```

```ensures
all crashes of a group have its target, kind and error, and reach all of its functions
no group's functions contain those of another group with the same target, kind and error
state/crashes/GROUP has the five smallest inputs, shrunk if the group is of crashes
an input that is fine is remembered, without a group
an event is recorded for each new group
```

## Implementation

A crash that reaches what a group reaches and more joins it. With equal functions only, most crashes had a group of their own, even when shrunk. If a later crash needs less than several groups do, they are joined, and the oldest number stays. Which groups there are in the end does not depend on the order; where a crash is that would fit in two does.

So a bug that needs strictly more code than another with the same error is hidden in the other's group, and one that can be reached in separate ways has several. Triage has to settle both. Groups outlive builds, as their key is the target's name.
