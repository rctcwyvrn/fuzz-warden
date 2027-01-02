---
name: discover
---

Lists the targets of a built package, with what a launch has to be checked against.

```py-sig
def discover(package: str, store_path: Path) -> list[Target]
```

```ensures
one Target for each in the package's manifest, with the package in front of its name
```

```test
jsonaf: (package) => parse and valid   # tests/test_manifest.py::test_discover
```

## Implementation

`key` is what everything that is found hangs on. The fuzzer promises that the name in it stays when the harness is edited.
