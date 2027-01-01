---
name: agent
---

`warden agent` works through the list of jobs: the harness developer makes a change, the gate judges it, and a second model reads what passes. `warden job` adds one by hand, which the planner will do later.

```py-sig
def turn(conn, config: Config, settings: Path, program: str = "claude") -> str | None
def agent(config: Config, settings: Path, once: bool) -> None
def add_job(config: Config, package: str, subject: str, goal: str, evidence: str) -> None
```

```requires
config.agent is set, with at least 2 worker sessions: one job takes two
no daemon runs with this state directory
```

```ensures
each attempt ends with an outcome and a reason, also after an exception
the account's limit does not count as a failure of the job
a change succeeds only if the gate and the review both let it pass
nothing is merged: a change that passes stays on refs/warden/attempt-N
```

```test
turn: (a session that changes only a README) => refused, with the gate's reason   # tests/test_develop.py::test_turn
turn: (the gate passes, the review objects) => refused, with the objection   # tests/test_review.py::test_turn_needs_both
```

## Implementation

Holds the lock that the daemon uses, as the gate and the developer need the cores. Fuzzing therefore rests while the agent works. To do both at once, they need cores of their own.
