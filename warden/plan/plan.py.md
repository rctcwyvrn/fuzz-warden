---
name: plan
---

The planner: which jobs are worth an hour. Crashes do not pass through it, as they always get a verdict.

```py-sig
MOST = 3
QUIET_HOURS = 6
RETRY_MINUTES = 30
def paused(conn, now: float) -> tuple[float, str] | None   # until when, and why
def due(conn, now: float) -> bool
def plan(conn, config, program=None) -> tuple[Outcome, list[int]]
```

```requires
`budget.wait` allows a planner session
```

```ensures
adds at most MOST jobs, and only for packages of the settings
an idea that a job takes up waits no more
it is not due while a job waits; otherwise after any attempt, or after QUIET_HOURS
a failed session is tried again after RETRY_MINUTES
it is due exactly if no job waits and it is not paused
```

```test
plan: (good, unknown package, good, a fourth) => two jobs   # tests/test_agents.py::test_plan
due: (...) => as above   # tests/test_agents.py::test_when_it_is_due
failed: (a session that failed) => paused with its error, and due after RETRY_MINUTES   # tests/test_models.py::test_planner_tries_again
```

## Implementation

Only a session that gave a plan counts as the last one, or a wrong setting or a limit would stop the work for hours. A failed one waits a little, so that it does not use up the day's sessions within an hour. `brief.md` is the system prompt.
