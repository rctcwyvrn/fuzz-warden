---
name: hunt
---

Fuzzes one planted bug on one core, until the check that it is for notices it or the time is up.

```py-sig
@dataclass(frozen=True)
class Outcome: noticed: bool; seconds: float; detail: str; cut_short: bool = False
def hunt(config: Config, bug: Bug, planted: Path, clean: Path, inputs: Path, cpu: int, seconds: float) -> Outcome
```

```requires
planted, clean: builds of the same harness, with and without the bug
inputs: a directory from seeds
nothing else uses the core, or the state directory
```

```ensures
noticed only if a crash replays with the bug's message, and passes without the bug
the fuzzer has ended
detail is the crash, or why nothing counted
never returns an outcome that was cut short: it raises, and hunt_all makes the outcome
```

## Implementation

It does not stop at the first crash, since one mistake can show in several checks, and only one is being tested. That the input passes on the clean build shows that the bug causes the failure, and not a real one that looks alike. An input that fails from the start counts as a crash, which AFL++ would skip by default. One that hangs from the start is left out, or AFL++ would not run at all. The directory stays afterwards, for looking at what was missed.
