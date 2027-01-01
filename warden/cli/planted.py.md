---
name: planted
---

Shows that the harnesses' checks can fail. Part of what the gate will ask of every change to a harness: it must still notice all of them.

```py-sig
def planted(config: Config, names: list[str], revision: str, seconds: float) -> bool
```

```requires
no daemon, agent or gate uses the state directory
names: PACKAGE or PACKAGE/BUG; empty for all
```

```ensures
true only if every chosen bug is noticed, as hunt defines it
one line for each
```

## Implementation

The work is in `hunt_all`. It uses the cores of the config, one bug each. First each target runs without bugs for a minute, and its inputs are where the hunts start. A bug that does not build counts as missed. MISSED means that the check is dead, or that the bug is too hard to reach in this time: look at which before changing either.
