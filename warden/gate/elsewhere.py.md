---
name: anywhere
---

A planted bug names a target and a message. If the target is new, the old harness has none of that name, and would seem to miss every bug. A copy of an existing target would then count as an improvement. So each old target gets to try, and any failure counts that needs the bug.

```py-sig
def anywhere(config: Config, found: list[Bug], built: dict[str, Path | None], seconds: float, on_end=...) -> dict[str, Outcome]
```

```requires
built: of the probe commit, which is the old harness with the new bugs
```

```ensures
noticed if any target of the old harness fails with the bug and passes without it
a bug that is noticed is not hunted again with the next target
cut_short if no target notices it and one of them could not be tried
```

```test
untried: (the first target cut short, the next ones miss it) => cut_short   # tests/test_gate.py::test_anywhere_remembers_what_was_cut_short
another: (a bug that names a target that does not exist) => noticed by another target   # tests/test_gate.py::test_anywhere
```

## Implementation

One target after the other, as hunt_all tells its outcomes apart by the bug's name only. The gate gives it ten times as long as the new harness took, and at least a minute: a harness that takes longer than that is as good as one that misses it.
