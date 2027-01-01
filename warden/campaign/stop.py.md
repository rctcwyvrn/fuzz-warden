---
name: stop
---

The only way in which fuzz-warden ends a process.

```py-sig
def stop(unit: str, prefix: str) -> None
```

```ensures
refuses names without the prefix, and patterns
returns when the unit has ended, or after systemd gave up
```

```test
others: (sshd.service) => ValueError   # tests/test_daemon.py::test_stop_refuses_others
```

## Implementation

By exact name, never by the name of a program. Callers check with `show` whether it worked.
