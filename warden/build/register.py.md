---
name: register
---

Makes a built package known, and the one that new leases use.

```py-sig
def register(conn: sqlite3.Connection, package: str, commit: str, store_path: Path) -> None
```

```requires
store_path: what package builds to at commit
```

```ensures
the package's latest build is this one, also if it was known before
```

## Implementation

In one transaction, so the daemon never sees a build without targets. Leases of older builds run to their end.
