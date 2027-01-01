---
name: turn
---

One attempt at one job, whatever kind it is.

```py-sig
def harness(conn, config, settings: Path, job, attempt: int, base: str, program="claude") -> Came
def turn(conn, config: Config, settings: Path, program: str = "claude") -> str | None
```

```requires
the caller is `apart`
```

```ensures
each attempt ends with an outcome and a reason, also after an exception
a change succeeds only if the gate and the review both let it pass
suspects of the developer become triage jobs, also if the change fails
what passes is merged into the agent's branch and is on probation; every change stays on refs/warden/attempt-N
```

```test
turn: (a session that changes only a README) => refused, with the gate's reason   # tests/test_develop.py::test_turn
both: (the gate passes, the review objects) => refused   # tests/test_review.py::test_turn_needs_both
```

## Implementation

The review comes last, as the gate refuses more and costs no session.
