---
name: Came
---

The loop treats every kind of job alike: an outcome, a reason for whoever tries next, and perhaps a commit.

```py-sig
@dataclass(frozen=True)
class Came: outcome: str; reason: str; commit: str | None = None
def unanswered(outcome: Outcome) -> Came | None
```

```ensures
None exactly if the session answered
the account's limit gives interrupted, which does not count as a failure of the job
```

```test
limit: (429) => interrupted   # tests/test_develop.py::test_turn
```

## Implementation

`outcome` has the values that the table attempts allows.
