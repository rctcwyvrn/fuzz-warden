---
name: needs
---

A fix must not break the library's own tests, so they have to be found and really run. Jane Street's releases have tests in plain libraries, which dune does not know to be tests: `dune runtest` runs nothing there, and passes.

```py-sig
def tested(directory: Path) -> bool
def needs(source: Path) -> list[str] | None
```

```requires
directory has a dune file
```

```ensures
None only if no directory with a dune file has a test
```

```test
needs: (inline tests that dune is not told of) => found, with their libraries   # tests/test_report.py::test_needs
```

## Implementation

`flake.nix.in` adds `(inline_tests)` to the first library of such a directory, with the same patterns; change them together. Names that are no package of the set are left out there.
