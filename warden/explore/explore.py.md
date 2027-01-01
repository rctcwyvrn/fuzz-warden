---
name: explore
---

The reverse engineer. Coverage shows what is not reached; only reading shows what is reached and not checked. It gives ideas and no changes, so that they can be compared with other work first.

```py-sig
MOST = 6
def task(conn, job, base: str, library: Path) -> str
def explore(conn, config, settings: Path, job, attempt: int, base: str, program="claude") -> Came
```

```requires
the caller is `apart`
```

```ensures
at most MOST ideas are kept, the first ones
it is told what waits, was done, was measured and was found before
it cannot edit files
```

```test
explore: (nine ideas) => six wait   # tests/test_agents.py::test_explore
```

## Implementation

`brief.md` is its system prompt. Each idea comes with a planted bug, as the gate will ask for one.
