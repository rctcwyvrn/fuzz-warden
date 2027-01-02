---
name: adopt
---

Makes jobs of what the planner has chosen, in a plan or in the chat.

```py-sig
MOST = 3; JOBS: dict  # the schema of the list
def adopt(conn: sqlite3.Connection, config: Config, chosen: list[dict], requested: bool = False) -> tuple[list[int], list[tuple[str, str]]]
```

```requires
chosen fits JOBS
```

```ensures
adds at most MOST jobs, and only for packages of the settings
each one that was chosen is either added, or refused with a reason
an idea that a job takes up waits no more, and one of another package stays
```

```test
plan: (good, unknown package, good, a fourth) => two jobs   # tests/test_agents.py::test_plan
```

## Implementation

`requested` is for what a person asked for: see `jobs.begin`.
