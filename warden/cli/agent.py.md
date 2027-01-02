---
name: agent
---

`warden agent` is the loop of all agents. `warden job` adds a job by hand.

```py-sig
def step(conn, config: Config, settings: Path, program="claude") -> tuple[str, float]
def agent(config: Config, settings: Path, once: bool) -> None
def add_job(config: Config, package: str, subject: str, goal: str, evidence: str) -> None
```

```requires
config.agent is set
```

```ensures
each step: new crashes are grouped and queued, merged changes on probation are looked at, a plan is made if it is due, and one job is done
a conflict between main and the agent's branch pauses the work until a person has merged them
with once, one step
after each step the agent's branch is pushed, if it changed and the settings say where to
```

```test
push: (one step) => pushed   # tests/test_push.py::test_every_round_pushes
step: (nothing waits) => a plan, and its first job at once   # tests/test_agents.py::test_step
```

## Implementation

Works beside a daemon, on cores of its own: see `agent/apart.py`. Grouping crashes needs no model, and takes at most MINUTES in each step.
