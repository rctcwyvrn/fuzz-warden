---
name: measure
---

Three numbers that can be compared between two versions of a harness: speed, which branches of the library it reaches, and what fails.

```py-sig
@dataclass(frozen=True)
class Measurement: speed: float; branches: frozenset[str]; errors: dict[str, Path]
def branches_in(lcov: str, leave_out: set[str]) -> frozenset[str]
def covered(store_path: Path, target: Target, campaign: Path) -> frozenset[str]
def measure(config, package: str, target: Target, store_path: Path, home: Path, cpu: int, seconds: float) -> Measurement
```

```ensures
no branch of the harness counts, nor of base and core
raises if the fuzzer did not work to the end: see short
```

```test
branches: (a library, a harness, base and angstrom) => library and angstrom   # tests/test_gate.py::test_branches
jsonaf:   (8 s) => branches, no errors                                        # tests/test_gate.py::test_measure
```

## Implementation

AFL++'s own count of edges is useless here: it includes the harness, so a longer harness looks like a better one. A branch is a place in the source, which both versions share unless a patch to the library moves it.

Each run starts from nothing and not from the old corpus. An input means something else once a generator changes, and a fresh start is as fair to both.

At most 50 crashes are replayed, one after the other.
