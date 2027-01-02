---
name: summaries
---

`warden summarize`: a process of its own, so that there is a summary also while the agents are busy, have no sessions left, or are dead.

```py-sig
LOCK: str; SECONDS: int
def own_cores(config: Config) -> set[int]
def summaries(config: Config, once: bool) -> None
```

```ensures
ends with a message without [agent.summary], or if another process has the lock
with once, one summary, due or not
a session of its own that was left open is closed at the start
```

```test
settings: (no [agent.summary]) => SystemExit; (cores to borrow) => not used   # tests/test_summarize.py::test_settings
```

## Implementation

It works on cores of the daemon that the gate does not borrow: on the agents' core it would disturb what the gate measures.

A session that fails is only printed. `due` lets the next one wait.
