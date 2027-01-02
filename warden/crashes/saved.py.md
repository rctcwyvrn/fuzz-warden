---
name: saved
---

The list of work for `warden crashes`.

```py-sig
def saved(conn: sqlite3.Connection, config: Config) -> list[Saved]
```

```ensures
nothing that the table crashes has for that target
each content once per target
nothing of a build without a manifest, as nobody can read its errors
crashes come before hangs, and small ones before large ones
```

## Implementation

An input is known by its content and not its path: several fuzzers of a target find the same one, and afl-fuzz renames the directory when it resumes. Small ones first, as they shrink faster and are better examples.
