---
name: plan
---

The planner: which jobs are worth an hour. Crashes do not pass through it, as they always get a verdict.

```py-sig
MOST = 3
QUIET_HOURS = 6
def due(conn, now: float) -> bool
def plan(conn, config, program="claude") -> tuple[Outcome, list[int]]
```

```requires
`budget.wait` allows a planner session
```

```ensures
adds at most MOST jobs, and only for packages of the settings
an idea that a job takes up waits no more
it is not due while a job waits; otherwise after any attempt, or after QUIET_HOURS
```

```test
plan: (good, unknown package, good, a fourth) => two jobs   # tests/test_agents.py::test_plan
due: (...) => as above   # tests/test_agents.py::test_when_it_is_due
```

## Implementation

A session that met the account's limit does not count as the last one, or nothing would happen for hours after the limit ends. `brief.md` is the system prompt.
