---
name: develop
---

Gives a job to the harness developer, and turns what it leaves into a commit for the gate. It does not judge.

```py-sig
@dataclass(frozen=True)
class Developed: outcome: Outcome; commit: str | None; unfinished: str | None = None
def task(job, failures, known, library: Path, change: Earlier | None = None) -> str
def develop(conn, config: Config, settings: Path, job: sqlite3.Row, attempt: int, base: str, program: str | None = None) -> Developed
```

```requires
the caller is `apart`, and budget.wait returned 0
base: what main is now
```

```ensures
commit is set exactly if the session answered and says that it changed something
the commit is on refs/warden/attempt-N, and on no branch
when it returns, no fuzzer of the session runs
earlier refusals are part of the task
unfinished is set only without an answer, and only if a model changed something; of two models it is the last one that did
the files start with the change of the last attempt that left one, if it still fits (`earlier.py`)
```

```test
develop: (a program that edits a file) => a commit with the edit   # tests/test_develop.py::test_develop
cut_off: (a session that runs out of time, then another attempt) => it starts with the unfinished files   # tests/test_develop.py::test_goes_on_from_what_was_left
again: (a second attempt) => the commit has both edits, on top of base   # tests/test_develop.py::test_goes_on_from_the_refused_change
```

## Implementation

The commit's message is ours and says only which job it is from: the agent's words could describe a bug.

`brief.md` is the system prompt. It says how to work and what the gate asks. What makes a good harness is in the harness repository's CLAUDE.md, where people need it too. When the gate changes, the brief has to.

A suspected bug stays in the answer, which is in the session's log in the state directory. Triage will take it from there.
