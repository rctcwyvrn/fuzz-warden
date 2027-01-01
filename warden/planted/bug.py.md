---
name: bug
---

What a planted bug is. Each proves that one check of a harness can fail, because a check that cannot looks just like one that finds nothing.

```py-sig
def parse(package: str, name: str, patch: str) -> Bug
def bugs(source: Path, commit: str, packages: list[str]) -> list[Bug]
```

```requires
above its diff, a patch has one line "Target: FILE/TEST NAME" and one "Message: REGULAR EXPRESSION"
```

```ensures
raises if either line is missing or there twice
bugs come from the commit, and only of these packages
Bug.key is the key that discover gives to the target
```

## Implementation

The target is a name and not a line, so that editing a harness does not invalidate its bugs. The message is matched with DOTALL, since s-expressions are broken into lines. It should match only the check that the bug is for: put quotes around a message that another one begins with.
