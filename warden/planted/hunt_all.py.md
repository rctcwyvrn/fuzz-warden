---
name: hunt_all
---

Hunts a list of planted bugs on the configured cores. `warden planted` prints the outcomes, and the gate judges by them.

```py-sig
def hunt_all(config: Config, found: list[Bug], built: dict[str, Path | None], seconds: float, on_end = ...) -> dict[str, Outcome]
```

```requires
built: has PACKAGE and PACKAGE/BUG for each bug, None if it does not build
the caller holds the lock of the state directory
```

```ensures
every bug has an outcome; what goes wrong with one is its outcome, and the others go on
all bugs of one target start from the same inputs
```

## Implementation

The inputs are queued before the hunts, and there are as many threads as cores, so a hunt that waits for inputs waits for something that already runs or is done.
