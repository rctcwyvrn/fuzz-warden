---
name: short
---

A campaign that is over when the function returns. Planted bugs get their first inputs from one, and the gate compares harnesses by them.

```py-sig
def short(config: Config, package: str, target: Target, store_path: Path, home: Path, cpu: int, seconds: float) -> dict[str, str]
```

```requires
home: a directory of the caller's that holds nothing to keep
target: of the build at store_path
seconds: enough for the first stats, which is a few
```

```ensures
home/out/plain has what the fuzzer saved, and the unit is gone
raises if at the end the launch check finds something wrong, so a result is always from a fuzzer that worked
```

```test
works: (jsonaf, 5 s) => stats with runs   # tests/test_gate.py::test_measure
```

## Implementation

The check comes at the end and not at the start, because its findings then hold for the whole run: an exit, unstable coverage, a missing mutator.
