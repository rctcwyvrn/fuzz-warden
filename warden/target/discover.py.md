---
name: discover
---

Lists the targets of a built package, with what a launch has to be checked against.

```py-sig
def discover(package: str, store_path: Path) -> list[Target]
```

```requires
store_path: an output of dune-fuzz's fuzzWorkspace
```

```ensures
one Target per line of `targets`
```

```test
jsonaf: (package) => parse and valid   # tests/test_pure.py::test_discover
```

## Implementation

The source comes from `share/coverage/source`, which every package has for its coverage reports, so dune-fuzz needs no change. `--takes-sequence` runs in an empty directory, since ppx_expect writes files.
