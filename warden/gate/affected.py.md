---
name: affected
---

Asks nix which fuzzers a change concerns. A file in `shared/` may be in many of them, and one that only changes a README concerns none.

```py-sig
def derivations(repository: Path, commit: str) -> dict[str, str]
def affected(old: dict[str, str], new: dict[str, str]) -> set[str]
```

```ensures
a package whose fuzzer would be the same, byte for byte, is not affected
```

```test
affected: (a same, b changed, c new) => b, c   # tests/test_gate.py::test_affected
```

## Implementation

Compares derivations, so nothing is built. Takes a few seconds the first time.
