---
name: workspace
---

What an agent can see: a copy of the harness repository, and the source of the library that its harness tests.

```py-sig
@dataclass(frozen=True)
class Workspace: home: Path; repository: Path; library: Path; campaigns: Path; saved: Path
def prepare(home: Path, source: Path, commit: str, fuzzer: Path) -> Workspace
```

```requires
home: a directory for this attempt only
fuzzer: has share/coverage/source, which every package of dune-fuzz has
```

```ensures
repository has the files of the commit, and nothing of git
library has no file that Claude Code would take for instructions
```

```test
prepare: (jsonaf) => both are there   # tests/test_develop.py::test_bench
```

## Implementation

The library's source is the one that was built, with the harness in it, so the lines in coverage reports match. Changing it has no effect: patches are how a library is changed.
