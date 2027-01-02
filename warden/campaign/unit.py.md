---
name: unit
---

Asks systemd about a unit by its exact name.

```py-sig
PATIENCE = 30
def systemctl(*args: str) -> str
def query(*args: str) -> str
def show(name: str) -> Unit
def manager() -> str
def forget_failure(name: str) -> None
```

```ensures
show works for units that do not exist, and says that they are not active
manager changes when the user's systemd or the machine restarts
query, show and manager ask again for PATIENCE seconds before they raise CalledProcessError
systemctl asks once
```

```test
again: (fails once, then answers) => the answer   # tests/test_pure.py::test_systemd_is_asked_again
gone: (fails for longer than PATIENCE) => CalledProcessError   # tests/test_pure.py::test_systemd_is_asked_again
```

## Implementation

A switch to another NixOS, which is how clover deploys, re-executes the user's systemd. Units go on, but calls fail for about a second. An error then says nothing about the unit. Use `systemctl` for what may not happen twice, such as a signal, and `query` for questions.

The process ids come from the unit's cgroup, so they include afl-fuzz's children, and no process outside. A unit that failed stays until `forget_failure`, which keeps its exit status readable.
