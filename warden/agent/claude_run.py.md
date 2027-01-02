---
name: claude_run
---

Runs a session on Claude Code, with its login or with a key.

```py-sig
def environment(model: Model, minutes: float) -> dict[str, str]
def run(model: Model, session: Session, log: Path, minutes: float, usd: float) -> Outcome
```

```requires
model.kind is claude-code
```

```ensures
when it returns, no process of the session's group is left
its own errors, such as a missing program or key, become a failed Outcome
the key is only in the program's environment
the server of the tools gets the clock (`clock.py`)
```

```test
answered: (a program that prints a result) => answered   # tests/test_agent.py::test_run
too_long: (a program that sleeps, and its child) => failed, both gone   # tests/test_agent.py::test_run_ends_what_takes_too_long
key: (a file) => the environment   # tests/test_models.py::test_key_for_claude_code
```

## Implementation

The server of the tools is a child of Claude Code and ends when its input closes. Whatever a tool starts must end with the server.

The log can begin with what another model said, so the outcome is read from its own part only.
