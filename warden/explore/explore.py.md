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

The brief has it look for strings that a parser wants in a certain order, because adding literals automatically did not
work. With 191 literals of `email_message` among the harness's 71 words, a planted bug behind `=?utf-8?b?` was still
missed in 5 of 5 hunts of 150 s, and another target reached 5 to 8% fewer branches in 75 s. With that one word added
instead, 8 of 8 hunts found it, in 22 s at the median.
