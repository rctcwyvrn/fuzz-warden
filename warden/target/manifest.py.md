---
name: manifest
---

Reads what a built package says about itself. Nothing else in warden knows which fuzzer built a package, or for which language.

```py-sig
def manifest(store_path: Path) -> Manifest
class NoManifest(RuntimeError)
```

```requires
store_path: a built package, whose files never change
```

```ensures
names of targets are unique
separator and mutator are there if any target takes operations
limits_memory only if the package says so
NoManifest if there is none, if it is for another version of the interface, or if it contradicts itself
```

```test
none: (a package without one) => NoManifest   # tests/test_manifest.py::test_refused
```

## Implementation

Builds from before the interface have none. They are not run and their crashes are not examined, rather than guessed at: building the package again is enough, and what was found is carried over.
