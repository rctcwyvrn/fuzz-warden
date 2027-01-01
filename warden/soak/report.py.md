---
name: report
---

Judges a soak from the store and systemd.

```py-sig
def report(conn: sqlite3.Connection, config: Config, since: float) -> str
```

```requires
before draining
```

```ensures
starts with PASS only if something was broken, all of it was noticed in time, nothing else failed, no unknown fuzzer runs, and cores were leased for 90% of the time
```

## Implementation

A kill must be noticed within 90 s, a freeze within 90 s more than `stall_seconds`. Hiccups are listed and do not count as failure.
