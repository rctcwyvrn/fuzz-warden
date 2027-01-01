---
name: queue
---

Every group of crashes gets a verdict, and no model decides whether it does.

```py-sig
AT_ONCE = 3
def subject(group: int) -> str
def queue(conn, config: Config) -> int
```

```ensures
at most AT_ONCE triage jobs wait
a group gets one job ever, also if that was shelved
groups from a build whose commit config.source does not have are left alone
```

```test
flood: (five groups) => three jobs, and a fourth once one is done   # tests/test_agents.py::test_queue
```

## Implementation

NEWEST is where the group's newest build comes from. Triage works on that commit, where the input is known to fail.
