---
name: order
---

Decides who works on a session. OpenCode's model spares the login's limits, and Claude checks what it made.

```py-sig
ONLY_CLAUDE: tuple[str, ...]
def costs(conn, now: float) -> list[tuple[float, float]]
def left(conn, agent: Agent, now: float) -> float
def failed_before(conn, attempt: int | None) -> bool
def order(conn, agent: Agent, role: str, attempt: int | None, now: float) -> tuple[str, ...]
def takes_over(by: str, role: str, outcome: Outcome) -> bool
```

```ensures
without [agent.opencode], and for the roles in ONLY_CLAUDE, Claude works alone
with `first`, OpenCode starts, except on a job that has failed before: there Claude does
Claude takes over whenever OpenCode gives no usable answer; OpenCode takes over when Claude is limited, or failed as the reverse engineer
once the day's dollars are spent, OpenCode starts nothing
```

```test
order: (roles, first, an earlier failure, no money left) => who works   # tests/test_opencode.py::test_order
```

## Implementation

Interrupted attempts do not count as failures here either, so after one the same model starts again.

Costs come from the events that `run.py` records when a model is done. What a session cost that warden did not live to see the end of is missing.
