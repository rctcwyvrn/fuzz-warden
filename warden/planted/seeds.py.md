---
name: seeds
---

Inputs that reach far into the library, for hunts to start from. From nothing, a hunt spends its time on finding out how to make a valid operation, and misses bugs that a real campaign would meet.

```py-sig
def seeds(config: Config, package: str, target: Target, clean: Path, cpu: int, seconds: float) -> Path
```

```requires
clean: a build without planted bugs
nothing else uses the core
```

```ensures
a directory with at least one input, and nothing but inputs
the fuzzer has ended
raises if it ended by itself
```

## Implementation

Made anew for each run of `planted`, so that the outcome does not depend on how long the machine has been fuzzing.
