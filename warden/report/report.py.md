---
name: report
---

One report for each finding that triage blames on a library. It stays in the state directory, and a person decides what is sent.

```py-sig
def place(config: Config, finding: int) -> Path
def subject(finding: int) -> str
def can_show(conn, package: str) -> bool
def queue(conn, package: str, finding: int) -> None
def heading(title: str, verdict: Verdict | None) -> str
def keep(config, finding: sqlite3.Row, desk: Desk, verdict: Verdict | None) -> Path
def report(conn, config, settings: Path, job, attempt: int, base: str, program="claude") -> Came
```

```requires
the caller is `apart`
base: a commit of config.source with nix/stock.nix
```

```ensures
no report is queued for a package whose language is not OCaml
a report is kept only if its program fails with the unpatched library, or if it says NOT CHECKED at the top
fix.patch is there only if it holds
what was measured is written by us, above what the model wrote
nothing leaves the machine
the second model of a session gets an empty desk, and has to call `source` itself
```

```test
report: (a program that shows it) => kept, with what was measured   # tests/test_report.py::test_report
report: (a program that passes) => a failed attempt, and no report   # tests/test_report.py::test_report
```

## Implementation

The brief, the program and the flake of a report are for OCaml. Findings in other languages stay as triage wrote them.

The reporter may answer that there is no bug. That ends the job, and the finding stays as it is, for a person to compare the two.

[settings] is unused; every kind of job is called the same way.
