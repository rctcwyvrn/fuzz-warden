---
name: hunt_all
---

Hunts a list of planted bugs on the configured cores. `warden planted` prints the outcomes, and the gate judges by them.

```py-sig
PASSING, FAILURES: types of errors; PAUSE = 10
def twice[T](work: Callable[[], T]) -> T
def hunt_all(config: Config, found: list[Bug], built: dict[str, Path | None], seconds: float, on_end = ...) -> dict[str, Outcome]
```

```requires
built: has PACKAGE and PACKAGE/BUG for each bug, None if it does not build
the caller holds the lock of the state directory
```

```ensures
every bug has an outcome; what goes wrong with one is its outcome, and the others go on
all bugs of one target start from the same inputs
a hunt that systemd or the machine breaks is repeated once; if it breaks again, its outcome is cut_short
what is wrong with the harness itself, such as a target that is not there, is not cut_short and not repeated
```

```test
once: (an error, then an outcome) => the outcome   # tests/test_planted.py::test_a_broken_hunt_is_repeated
always: (errors) => cut_short, and the other bugs have outcomes   # tests/test_planted.py::test_a_broken_hunt_is_repeated
```

## Implementation

An error is not a miss. A deploy during a gate once made two hunts of the old harness fail, and the gate praised the change for noticing what the old one had not been tried on.

The inputs are queued before the hunts, and there are as many threads as cores, so a hunt that waits for inputs waits for something that already runs or is done.
