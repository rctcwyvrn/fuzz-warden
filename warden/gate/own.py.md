---
name: own
---

Finds files of the harness that a package puts between those of the library, such as something that stands in for TLS. A manifest only names whole directories, so the gate praised changes for reaching code that they had brought along.

```py-sig
PLACES: tuple[str, ...]  # of the harness repository
def own(source: Path, commit: str, store_path: Path) -> frozenset[str]
```

```requires
store_path: a build of the package from that commit
```

```ensures
names are relative to the build's source, as in coverage reports
a file counts as the harness's exactly if the commit has one with the same content in PLACES
nothing of the build has to declare it, so a change cannot leave its own file out
```

```test
own: (a stand-in moved into src/, a file of the library) => only the stand-in   # tests/test_own.py::test_own
```

## Implementation

Limits that are known: a file that the package edits after copying it, or that a patch creates, is not recognised. Whoever reviews a change reads `packages/` and `patches/`.

A change that copies a file of the library into the harness only loses the credit for reaching it. Branches that are lost never count against a change, so nothing can be hidden like this.

Groups of crashes (`crashes/reached.py`) still go by directories alone. Other rules there would give new names to groups that exist.
