---
name: score
---

How much a campaign deserves the next core.

```py-sig
def score(h: History, max_gap_hours: float) -> float
```

```requires
h.weight > 0
```

```ensures
grows with recent finds per CPU-hour and with waiting
falls with other variants of the target that run
a main variant that waited for more than max_gap_hours beats all that did not
```

```test
order: (one change at a time) => higher or lower   # tests/test_pure.py::test_score
```

## Implementation

The rate counts as its logarithm, since new campaigns find thousands of edges in their first minutes. What never ran gets a rate of 1000 and the longest wait.
