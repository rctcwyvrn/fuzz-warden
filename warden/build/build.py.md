---
name: build
---

Builds a package from a commit. What runs can therefore always be traced to a commit.

```py-sig
def commit_of(source: Path, revision: str) -> str
def build(conn, config: Config, package: str, revision: str) -> Path
```

```requires
package: in dune-fuzz's flake
```

```ensures
the result has a GC root in `state/roots`
changes that are not committed are not in it
exits with nix's words if it does not build
```

```test
commit: (main) => git rev-parse main   # tests/test_pure.py::test_config_and_commit
```

## Implementation

`git+file://...?rev=` has nix read the commit and not the working tree. The roots are not named `result*`, which some clean-up tools remove.

One build at a time, on four threads: nix's daemon makes it, outside of any limits that warden has.
