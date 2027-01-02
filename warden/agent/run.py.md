---
name: run
---

One session: a role, a directory, a task, and a schema that the answer must fit. It decides nothing about the answer.

```py-sig
@dataclass(frozen=True)
class Session: role: str; directory: Path; system: str; task: str; schema: dict; tools; server; writes: bool; also; reset
def die_with_parent() -> None
def run(conn, config: Config, session: Session, attempt: int | None = None, program: str = "claude") -> Outcome
```

```requires
config.agent is set
reset, if the session can change anything: it undoes that
budget.wait returned 0 for this role
the process has one thread: code runs between fork and exec
```

```ensures
when it returns, no process of the session's group is left
if warden dies, the session's main process dies too
every session has a row, which says how it ended, and a log in state/sessions
the session's environment has nothing but what KEPT lists and the time limit for tools
each model that `order` names tries at most once, the next one only if `takes_over` says so
the second model starts from what `reset` leaves, and not from what the first did
limited if Claude was limited and nobody answered, whatever else failed
the events model_started and model_ended say who worked, how it ended and what it cost
one row and one daily-budget slot for the logical session; its cost is the sum of both providers
```

```test
answered: (a program that prints a result) => answered, row and log   # tests/test_agent.py::test_run
too_long: (a program that sleeps, and its child) => failed, both gone  # tests/test_agent.py::test_run_ends_what_takes_too_long
orphan: (warden is killed) => the session is gone   # tests/test_agent.py::test_session_dies_with_warden
opencode: (limited claude, fake opencode) => answered, one row, both costs  # tests/test_opencode.py::test_opencode_takes_over
claude: (opencode without an answer, claude) => claude's answer, both costs  # tests/test_opencode.py::test_claude_takes_over
```

## Implementation

The environment is a list of what is kept, because things like `SSH_AUTH_SOCK` must not get through. HOME has to, as the login is there; the file tools do not reach it. `opencode_run.py` builds an environment of its own, with a private HOME/XDG and the Tinfoil key. Both models write to the same log, one after the other, and Claude's outcome is read from its own part only.

The server of the tools is a child of Claude Code and ends when its input closes. Whatever a tool starts must end with the server. OpenCode's server stays outside the sandbox, bridged by `relay.py`.

An exception in warden itself also ends the session, and its row then says failed. Each model gets the whole time of a session, so two can take twice as long.
