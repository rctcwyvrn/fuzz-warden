---
name: allowance
---

Limits belong to a model, not to the loop: while one rests, others go on.

```py-sig
def costs(conn, name: str, now: float) -> list[tuple[float, float]]
def left(conn, agent: Agent, name: str, now: float) -> float
def rests(conn, agent: Agent, name: str, now: float) -> float
def role_rests(conn, agent: Agent, role: str, now: float) -> float
```

```ensures
a model whose last session hit a limit rests for limit_pause_minutes
one that has cost usd_a_day in 24 hours rests until enough of that is a day old
without usd_a_day, left is infinite
costs from before a reset (`window.py`) do not count
```

```test
money: (3 and 2.5 dollars of 5) => a day, from the first   # tests/test_models.py::test_money
limit: (one model) => only roles without another wait   # tests/test_models.py::test_limit_of_one_model
```

## Implementation

Reads the events model_ended that `run.py` records. What a session cost that warden did not live to see the end of is missing. Two models on one login are counted apart, so each has to find the login's limit by itself.
