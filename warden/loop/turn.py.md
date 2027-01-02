---
name: turn
---

One attempt at one job, whatever kind it is.

```py-sig
def reviewed(conn, config, attempt: int, base: str, head: str, program: str | None) -> Review
ROLE: dict[str, str]  # by kind of job
def harness(conn, config, settings: Path, job, attempt: int, base: str, program=None) -> Came
def turn(conn, config: Config, settings: Path, program: str | None = None) -> str | None
```

```requires
the caller is `apart`
```

```ensures
each attempt ends with an outcome and a reason, also after an exception
the reason starts with what decided: the merge, the review or the gate, and then the developer's summary
a change succeeds only if the gate and the review both let it pass
a change that passed the gate waits up to REVIEW_HOURS for a limited reviewer; then the attempt is interrupted
a change whose session gave no answer never reaches the gate, and is recorded for the next attempt
suspects of the developer become triage jobs, also if the change fails
what passes is merged into the agent's branch and is on probation; every change stays on refs/warden/attempt-N
```

```test
turn: (a session that changes only a README) => refused, with the gate's reason   # tests/test_develop.py::test_turn
both: (the gate passes, the review objects) => refused, and the reason starts with the objection   # tests/test_review.py::test_turn_needs_both
waits: (the reviewer is limited, then answers) => succeeded, and developed once   # tests/test_review.py::test_waits_for_the_reviewer
```

## Implementation

The gate has the cores of `[agent].borrow` too, and only the gate: sessions and the wait for a review would keep them from the fuzzers for nothing.

Whoever shows reasons cuts them: the planner's digest after 500 characters. With the developer's summary in front, the planner saw what the developer thought of a change, and not why it was refused.

The review comes last, as the gate refuses more and costs no session.

Nothing else of the agents' runs while a change waits for its review. Without the wait, an interrupted job would go through a session and the gate again and again while the reviewer is limited. Jobs of an agent whose models all rest are passed over.
