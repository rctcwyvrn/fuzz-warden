---
name: probation
---

The gate looks for minutes. Some harm shows only after hours: a flood of crashes, or runs that affect each other. So each merged change is watched until the fuzzers that it changed have run for a day of CPU time.

```py-sig
HOURS = 24; FLOOD = 50; HUNT_SECONDS = 300
def cpu_hours(conn, merge) -> float
def harm(conn, config, merge) -> str | None
def lost_bugs(config, merge) -> list[str]
def probation(conn, config) -> list[str]
```

```requires
the caller is `apart`
```

```ensures
reverted if a target does not run any more, which includes lost stability; if it floods and triage blames the harness; or if a planted bug is lost at the end
crashes alone are no reason: finding them is what the change is for
the newest change of a package is blamed first, and older ones get another look without it
if it cannot be reverted, a job to repair it is added
```

```test
probation: (many crashes, no verdict) => stays; (a verdict "harness") => reverted   # tests/test_merge.py::test_probation
stability: (leases that fail) => reverted   # tests/test_merge.py::test_what_does_not_run_is_reverted
```

## Implementation

Counts all builds of the package since the merge, so a later change does not restart the clock of an earlier one.
