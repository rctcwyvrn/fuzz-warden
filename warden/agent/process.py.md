---
name: process
---

What programs of all kinds have in common.

```py-sig
KEPT: tuple[str, ...]
def die_with_parent() -> None
def kept() -> dict[str, str]
```

```requires
die_with_parent: for preexec_fn, in a process with one thread
```

```ensures
no variable but those in KEPT is passed on
if warden dies, the program dies too
```

```test
orphan: (warden is killed) => the session is gone   # tests/test_agent.py::test_session_dies_with_warden
```

## Implementation

The environment is a list of what is kept, because things like `SSH_AUTH_SOCK` must not get through. HOME has to, as Claude Code's login is there; the file tools do not reach it. OpenCode gets another HOME: see `sandbox.py`.
