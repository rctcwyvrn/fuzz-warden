---
name: attempt
---

Like `build`, for commits that may be broken. The log goes to the one who wrote them.

```py-sig
@dataclass(frozen=True)
class Built: path: Path | None; log: str
def attempt(repository: Path, commit: str, attribute: str, root: Path) -> Built
```

```ensures
path is None exactly if the build failed, and log then has the compiler's last words
root is a GC root for the result
```

## Implementation

Does not register the package, so the daemon never runs something that was only tried.

One build at a time, on four threads: nix's daemon makes it, outside of any limits that warden has.
