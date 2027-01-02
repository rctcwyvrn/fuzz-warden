---
name: run
---

One session: a role, a directory, a task, and a schema that the answer must fit. It decides nothing about the answer.

```py-sig
RUNNERS: dict[str, Callable]  # by Model.kind
@dataclass(frozen=True)
class Session: role: str; directory: Path; system: str; task: str; schema: dict; tools; server; writes: bool; also; reset
def run(conn, config: Config, session: Session, attempt: int | None = None, program: str | None = None) -> Outcome
```

```requires
config.agent is set
reset, if the session can change anything: it undoes that
the process has one thread: code runs between fork and exec
```

```ensures
when it returns, no process of the session's group is left
every session has a row, which says how it ended, and a log in state/sessions
each model that `order` names tries at most once, the next one only if there is no answer
the task ends with the time that the session has (`clock.py`)
the second model starts from what `reset` leaves, and not from what the first did
limited if one of them was limited and nobody answered, or if all rest
the events model_started and model_ended say who worked, how it ended and what it cost
one row and one slot of the day's sessions, with the cost of both models
```

```test
run: (a program that prints a result) => answered, row and log   # tests/test_agent.py::test_run
limit: (limited claude, fake opencode) => answered, one row, both costs   # tests/test_opencode.py::test_opencode_takes_over
no_answer: (opencode without an answer, claude) => claude's answer, both costs   # tests/test_opencode.py::test_claude_takes_over
```

## Implementation

An exception in warden itself also ends the session, and its row then says failed. Each model gets the whole time of a session, so two can take twice as long.

`program` is for tests: a script in the place of every Claude Code.
