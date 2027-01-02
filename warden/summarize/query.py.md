---
name: query
---

The store is a SQLite database, which file tools cannot read. This is how the summarizer reads it.

```py-sig
ROWS: int; SECONDS: int
def query(state: Path, sql: str) -> str
```

```requires
the store exists
```

```ensures
nothing is written, neither to the store nor to another file
one statement, at most ROWS rows, and about SECONDS seconds of work
raises sqlite3.Error for anything that is not a select
```

```test
writes: (delete, create, vacuum into, attach, pragma, two statements) => sqlite3.Error   # tests/test_summarize.py::test_query_changes_nothing
```

## Implementation

`mode=ro` protects only the store itself: `vacuum into` and `attach` could still make files. So the authorizer allows what a select needs, and nothing else.
