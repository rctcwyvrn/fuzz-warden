---
name: restore
---

Puts files back as they were. Agents have no shell and their file tools cannot delete, so without this they could not get rid of a planted bug that an earlier attempt added, and the gate asks that each one is noticed.

```py-sig
def restore(source: Path, base: str, directory: Path, file: str) -> list[str]
```

```requires
directory: the agent's copy of the repository
file: as git names it, or empty for everything
```

```ensures
the files are as in base, and those that base does not have are gone
ValueError, and nothing changes, if the file was not changed
no name from the agent becomes a path: it only chooses among those that git lists
```

```test
one: (a new file, a changed one, a removed one) => each as before   # tests/test_earlier.py::test_restore
outside: ("../x") => ValueError                                     # tests/test_earlier.py::test_restore
```

## Implementation

Base is the harness without an earlier attempt's change, so an empty name takes that out as well.

git does not follow links to directories when it lists files, so no path leads out of the directory.
