---
name: service
---

Installs, starts and stops the daemon, the agents and the summaries as units, and says whether they work.

```py-sig
DIRECTORY: Path; PATIENCE: int; ACTIONS: tuple[str, ...]
def linger() -> str
def install(config, settings: Path, which: str) -> str
def begin(config, which: str, action: str) -> str
def stop(config, which: str) -> str
def status(config, which: str) -> tuple[str, bool]
def service(config, settings: Path, action: str, which: list[str]) -> bool
```

```requires
which: keys of LOCKS
```

```ensures
install starts nothing now, and enables the unit and lingering
start and restart return only when the unit's own process holds the lock, and otherwise show the log
they refuse, and stop nothing, while a process outside of the unit holds it
without names it is about the daemon only, and status about all
only units with these exact names are touched
```

```test
life: (install, start, restart, stop) => works, a new process, gone   # tests/test_service.py::test_life
other: (a daemon by hand) => refused, and it goes on   # tests/test_service.py::test_somebody_else_runs_it
gone: (the checkout is removed) => status says so   # tests/test_service.py::test_checkout_is_gone
```

## Implementation

An active unit says little: nix-shell may still be fetching, or the daemon may end at once because of a lock. Holding the lock is what shows that it works.

The agents and the summaries are never started by default, as they cost money. Summaries are installed only with an [agent.summary].
