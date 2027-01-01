---
name: candidates
---

What may run next, best first, for the latest build of each package.

```py-sig
def candidates(conn, config: Config, now: float) -> list[Candidate]
def quarantined(conn, target_id: int, variant: str, limit: int) -> bool
```

```ensures
leaves out variants that the package is `without`, what has a live lease, and what failed max_failures times in a row
```

```test
quarantine: (always broken) => stops after three   # tests/test_daemon.py::test_quarantine
```

## Implementation

Quarantine belongs to a build, because a new one has new target rows. The rate comes from the last two leases.
