---
name: candidates
---

What may run next, best first, for the latest build of each package.

```py-sig
def candidates(conn, config: Config, now: float) -> list[Candidate]
def skipped(config: Config, target: sqlite3.Row) -> bool
def quarantined(conn, target_id: int, variant: str, limit: int) -> bool
```

```ensures
leaves out targets that the package's `skip` names, variants that it is `without`, what has a live lease, and what failed max_failures times in a row
```

```test
quarantine: (always broken) => stops after three   # tests/test_daemon.py::test_quarantine
skip: (one of two targets is skipped) => only the other   # tests/test_daemon.py::test_skip
```

## Implementation

`skip` is for tests in a library's own source that reach almost nothing, and that the harness repository cannot remove. A lease that is live when a target becomes skipped goes on to its end. The gate still compares skipped targets.

Quarantine belongs to a build, because a new one has new target rows. The rate comes from the last two leases.
