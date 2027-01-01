---
name: events
---

What happened, in order, for people and for the soak's report.

```py-sig
def record(conn: sqlite3.Connection, kind: str, **payload) -> None
def recent(conn: sqlite3.Connection, count: int) -> list[dict]
```

```requires
payload: can be written as JSON
```

```ensures
recent returns the latest events, the oldest of them first
```

## Implementation

`recent` merges the payload with `at` and `kind`, so a payload must not use these names.
