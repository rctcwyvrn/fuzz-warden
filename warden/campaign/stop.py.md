---
name: stop
---

The only way in which fuzz-warden ends a process.

```py-sig
def ask(unit: str) -> bool
def stop(unit: str, prefix: str) -> None
```

```ensures
refuses names without the prefix, and patterns
returns when the unit has ended, or after systemd gave up
afl-fuzz gets the chance to write its last stats
a systemd that does not answer is asked again, for as long as unit.PATIENCE
```

```test
again: (systemd fails once) => asked again; (no such unit) => asked once   # tests/test_pure.py::test_stop_is_asked_again
others: (sshd.service) => ValueError   # tests/test_daemon.py::test_stop_refuses_others
last_stats: (stopped 5 s after the last stats) => they are newer   # tests/test_gate.py::test_short_has_the_last_stats
```

## Implementation

By exact name, never by the name of a program. Callers check with `show` whether it worked.

systemd only tells the unit's main process, which is the sandbox. That dies at once, and afl-fuzz with it. So afl-fuzz is asked first, and has PATIENCE seconds. When a unit ends because of RuntimeMaxSec, nobody asks, and its stats are up to ten seconds old.
