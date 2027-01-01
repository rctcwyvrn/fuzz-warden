---
name: build
---

Builds packages with and without their planted bugs, from a commit.

```py-sig
def build_all(config: Config, commit: str, found: list[Bug]) -> dict[str, Path | None]
```

```requires
the source's flake has planted.PACKAGE.BUG for planted/PACKAGE/BUG.patch
```

```ensures
has PACKAGE for each package and PACKAGE/BUG for each bug; None if it does not build
```

## Implementation

Builds three at once, which a first call does for all together. The second makes the links that keep them from being collected, and tells which failed.
