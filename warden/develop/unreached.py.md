---
name: unreached
---

Shows an agent where its harness does not get to, which is where most ideas for a better one come from.

```py-sig
def by_file(lcov: str, leave_out: set[str], own: frozenset[str] = frozenset()) -> dict[str, tuple[int, int, list[int]]]
def summary(files) -> str
def lines(files, file: str, library: Path) -> str
```

```requires
leave_out: the directories of the harness
own: its files elsewhere, from `gate/own.py`
library: the source that was built
```

```ensures
only the library's own files are there, not its dependencies
lines raises ValueError for a file that is not in files, so nothing else can be read with it
```

```test
unreached: (one of two branches) => 1 of 2, and the line with its text   # tests/test_develop.py::test_unreached
```

## Implementation

A line may have several branches, and is listed if one of them was not reached. Code that runs before the first input, such as the top level of a module, always looks unreached; the brief says so.
