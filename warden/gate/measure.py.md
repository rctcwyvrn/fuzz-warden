---
name: measure
---

Three numbers that can be compared between two versions of a harness: speed, which branches of the library it reaches, and what fails.

```py-sig
@dataclass(frozen=True)
class Measurement: speed: float; branches: frozenset[str]; errors: dict[str, Path]
class Ignored: harness: frozenset[str]; general: frozenset[str]; files: frozenset[str] = frozenset()
def ignored(*store_paths: Path, files: frozenset[str] = frozenset()) -> Ignored
def branches_in(lcov: str, leave_out: Ignored) -> frozenset[str]
def coverage(store_path: Path, target: Target, campaign: Path) -> str
def measure(config, package: str, target: Target, store_path: Path, home: Path, cpu: int, seconds: float, leave_out: Ignored | None = None) -> Measurement
```

```ensures
no branch of the harness counts, also not in single files between those of the library (`own.py`), nor of the libraries that the manifest calls general, like base and core
raises if the fuzzer did not work to the end: see short
```

```test
branches: (a library, a stand-in in it, a harness, base and angstrom) => library and angstrom   # tests/test_gate.py::test_branches
jsonaf:   (8 s) => branches, no errors                                        # tests/test_gate.py::test_measure
```

## Implementation

The gate leaves out what the old or the new build names. The harness repository decides how a package is built, so a change could otherwise drop its own directory from the list and be praised for reaching it.

AFL++'s own count of edges is useless here: it includes the harness, so a longer harness looks like a better one. A branch is a place in the source, which both versions share unless a patch to the library moves it.

Each run starts from nothing and not from the old corpus. An input means something else once a generator changes, and a fresh start is as fair to both.

At most 50 crashes are replayed, one after the other.
