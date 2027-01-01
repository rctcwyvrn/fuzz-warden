---
name: crashes
---

Examines what fuzzers saved since the last time, and lists all groups.

```py-sig
def crashes(config: Config, minutes: float, cpu: int | None = None) -> str
def listing(conn: sqlite3.Connection) -> str
```

```ensures
it starts no new input after the given minutes, and says how many are left
it uses one core: the given one, or one that config.cores does not have
one that could not be examined is tried again the next time
only one runs per state directory
```

## Implementation

A process of its own, not part of the daemon: a replay may take 30 s, and the daemon has fuzzers to watch. Each input is stored once it is done, so it can be stopped at any time. Its children inherit the core.
