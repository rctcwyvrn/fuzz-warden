---
name: unit
---

Asks systemd about a unit by its exact name.

```py-sig
def systemctl(*args: str) -> str
def show(name: str) -> Unit
def manager() -> str
def forget_failure(name: str) -> None
```

```ensures
show works for units that do not exist, and says that they are not active
manager changes when the user's systemd or the machine restarts
```

## Implementation

The process ids come from the unit's cgroup, so they include afl-fuzz's children, and no process outside. A unit that failed stays until `forget_failure`, which keeps its exit status readable.
