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
a limited outcome of any role but the reviewer, or a failed explorer, is retried once through fallback when config.agent.fallback is set
the fallback starts from what `reset` leaves, and not from what Claude did
one row and one daily-budget slot for the logical session; its cost is the sum of both providers
```

```test
answered: (a program that prints a result) => answered, row and log   # tests/test_agent.py::test_run
too_long: (a program that sleeps, and its child) => failed, both gone  # tests/test_agent.py::test_run_ends_what_takes_too_long
orphan: (warden is killed) => the session is gone   # tests/test_agent.py::test_session_dies_with_warden
fallback: (limited claude, fake opencode) => answered, one row, both costs  # tests/test_fallback.py::test_run_falls_back
```

## Implementation

The environment is a list of what is kept, because things like `SSH_AUTH_SOCK` must not get through. HOME has to, as the login is there; the file tools do not reach it. The fallback builds its own environment in `fallback.py`, adding its private HOME/XDG and the Tinfoil key, and logs to the same file after the Claude output.

The server of the tools is a child of Claude Code and ends when its input closes. Whatever a tool starts must end with the server. The fallback keeps its server outside the sandbox and bridges it with `relay.py`.

An exception in warden itself also ends the session, and its row then says failed. When a fallback after a Claude limit also fails, the outcome stays limited so the account's pause still applies.
