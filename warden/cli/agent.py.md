---
name: agent
---

`warden agent` works through the list of jobs: the harness developer makes a change, and the gate judges it. `warden job` adds one by hand, which the planner will do later.

```py-sig
def turn(conn, config: Config, settings: Path, program: str = "claude") -> str | None
def agent(config: Config, settings: Path, once: bool) -> None
def add_job(config: Config, package: str, subject: str, goal: str, evidence: str) -> None
```

```requires
config.agent is set
no daemon runs with this state directory
```

```ensures
each attempt ends with an outcome and a reason, also after an exception
the account's limit does not count as a failure of the job
nothing is merged: a change that passes stays on refs/warden/attempt-N
```

```test
turn: (a session that changes only a README) => refused, with the gate's reason   # tests/test_develop.py::test_turn
```

## Implementation

Holds the lock that the daemon uses, as the gate and the developer need the cores. Fuzzing therefore rests while the agent works. To do both at once, they need cores of their own.
