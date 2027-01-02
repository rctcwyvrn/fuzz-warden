---
name: gate
---

`warden gate HEAD`: the gate's verdict on a commit, for people. It merges nothing.

```py-sig
def gate(config: Config, head: str, base: str, compare_seconds: float, hunt_seconds: float) -> bool
```

```ensures
prints each step and the verdict, and returns whether the change passes
```

## Implementation

Takes the agent's place, with its lock, its cores and those that it may borrow, so it runs beside a daemon but not beside the agent.
