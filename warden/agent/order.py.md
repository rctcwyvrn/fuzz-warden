---
name: order
---

Decides who works on a session, and who takes over if there is no answer.

```py-sig
TAKE_TURNS: tuple[str, ...]
def failed_before(conn, attempt: int | None) -> bool
def wrote(conn, attempt: int | None) -> str | None
def order(conn, agent: Agent, role: str, attempt: int | None, now: float) -> tuple[str, ...]
```

```ensures
the primary model of the role comes first, and then the fallback
models that rest are left out, so there may be none
on a job that has failed before, the fallback starts, for the roles in TAKE_TURNS
a reviewer that did not write the change comes before the one that did
```

```test
order: (roles, an earlier failure) => who works   # tests/test_models.py::test_primary_then_fallback
reviewer: (the writer is the primary) => the other one first   # tests/test_models.py::test_nobody_reviews_their_own_change
```

## Implementation

Interrupted attempts do not count as failures here either, so after one the same model starts again. Nor do those from before a shelved job was opened again.

If the only other reviewer rests or there is none, the writer's model reviews, in a new session that does not see the first. "The writer" is the model of this attempt. If it went on from the change of another model (`develop/earlier.py`), that model may review a change that is partly its own, and has then been worked on by someone else.

Triage keeps its order, as nothing checks its verdicts.
