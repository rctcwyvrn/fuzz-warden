---
name: Desk
---

The reporter's tools. It has no shell, and no harness: the point is to see whether the bug is there without one.

```py-sig
class Desk: repository: Path; base: str; home: Path
  def source(self, library: str) -> str
  def verdict(self, libraries: list[str]) -> Verdict
  def check(self, libraries: list[str]) -> str
def tools(desk: Desk) -> list[Tool]
```

```requires
home/desk exists, and the session writes nowhere else
```

```ensures
home/report is the directory of the report, as of the last check
the fix is the difference between source/ and what `source` put there
```

```test
desk: (the source, a program, a change) => a verdict   # tests/test_report.py::test_desk
```

## Implementation

The model edits the source instead of writing a patch, which it often gets wrong. Its own copy of the original is out of its reach.

`report.py` asks for the verdict again when the session is over, from the files as they are then. Unless they changed, nix has the result already.
