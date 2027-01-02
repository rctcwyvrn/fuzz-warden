---
name: window
---

All limits of a day look back 24 hours. A person can let one of them begin anew, for example if a bug has used it up.

```py-sig
DAY: int; BUDGETS: tuple[str, ...]
def begins(conn: sqlite3.Connection, budget: str, now: float) -> float
def reset(conn: sqlite3.Connection, budgets: Sequence[str]) -> None
```

```requires
each budget is one of BUDGETS
```

```ensures
never more than a day back
what was before a reset does not count for that budget, and still counts for the others
no session and no cost is changed or removed
```

```test
reset: (all used up, reset one) => only that one is free   # tests/test_budget.py::test_each_apart
```

## Implementation

"dollars" are those of all models with `usd_a_day`. What a provider limits is not ours to reset, so a model that hit such a limit still rests.
