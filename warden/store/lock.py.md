---
name: only_daemon
---

Only one process may start and end leases, and only one may examine crashes.

```py-sig
def only_daemon(state: Path, name: str = "lock") -> ContextManager[bool]
```

```ensures
yields True to one holder of a name at a time, and False to the others
```

```test
second_is_refused: (two at once) => True, False   # tests/test_daemon.py::test_one_daemon
```

## Implementation

A file lock, which the kernel drops when the process dies. The file itself stays and means nothing.
