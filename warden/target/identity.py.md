---
name: identity
---

dune-fuzz names a target by its line, which changes when anything above it is edited. Campaigns need a name that stays: package, file and test name.

```py-sig
def test_name(source: str, line: int) -> str | None
def keys(package: str, targets: list[tuple[str, str | None]]) -> list[str]
```

```requires
line: from 1
targets: a location as in the package's `targets` file, and the test name
```

```ensures
keys are unique and in the order of targets
keys do not depend on line numbers, only on their order
```

```test
edits_above: (a.ml:12 x) and (a.ml:112 x) => same key   # tests/test_pure.py::test_keys_survive_edits_above
```

```test
names: (each kind of test) => its name   # tests/test_pure.py::test_names
```

## Implementation

Tests without a name are `unnamed`. Equal names in a file are numbered `~2`, `~3` by line, so adding another one above them does shift those. Renaming a test makes a new target.
