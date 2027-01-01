---
name: triage
---

Most failures are the harness's fault, and a wrong claim against a library costs its maintainers time. So every failure is judged before anything else is done with it: crashes that the daemon found, and what a developer suspects.

```py-sig
def group_of(conn, job) -> tuple[int | None, sqlite3.Row | None]
def task(conn, job, library: Path, saved: list[Path]) -> str
def triage(conn, config, settings: Path, job, attempt: int, base: str, program="claude") -> Came
```

```requires
the caller is `apart`
```

```ensures
a verdict harness, library or known becomes a finding
harness also becomes a job for the harness developer, and library one for the reporter
unclear is a failed attempt
none of its edits is kept
```

```test
triage: (unclear, then harness) => tried again, then a finding and a job   # tests/test_agents.py::test_triage
suspect: (from a developer) => a triage job   # tests/test_agents.py::test_suspects_become_jobs
```

## Implementation

It may edit its copy: a test with fixed steps is the best evidence that there is without a program of its own, which is the reporter's work. The verdict "library" therefore means "shown through this harness's build", and not yet "reproduced on the unpatched library".
