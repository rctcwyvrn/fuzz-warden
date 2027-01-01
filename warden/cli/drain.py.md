---
name: drain
---

Ends all leases cleanly, for an update or to have the machine back.

```py-sig
def drain(config: Config) -> str
def resume(config: Config) -> None
```

```ensures
no new lease starts until resume
```

```test
drain: (a live lease) => ended   # tests/test_daemon.py::test_adopts_ends_and_drains
```

## Implementation

Only one process may end leases. So if a daemon runs, this only leaves it a note, and it takes a round until leases end.
