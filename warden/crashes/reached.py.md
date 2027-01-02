---
name: reached
---

One check can fail for several reasons, like "the total depends on the order". The functions of the library that a shrunk crash reaches tell some of them apart.

```py-sig
def reached(store_path: Path, fuzzer: str, location: str, data: bytes) -> frozenset[str]
def functions_in(lcov: str, leave_out: set[str]) -> frozenset[str]
def harness_directories(store_path: Path) -> set[str]
```

```ensures
each element is a file and a function
neither the harness nor dependencies are among them
raises if the input could not be run
```

```test
own only:   (lib/a.ml f reached, g not; sequence/h.ml and dependencies/base reached)  => {lib/a.ml f}
```

## Implementation

Functions and not lines: with lines, each difference in a payload would be a group. It uses `fuzz --coverage`, which every built package has. What the harness is, the manifest says. A dependency that is fuzzed on purpose is left out too, so its bugs are told apart by their error only.
