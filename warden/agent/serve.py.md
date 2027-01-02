---
name: serve
---

How a session without a shell gets things done: it calls tools of ours, and each does one thing that warden can answer for.

```py-sig
@dataclass(frozen=True)
class Tool: name: str; description: str; parameters: dict; call: Callable[..., str]
def shorten(text: str) -> str
def call(tools: dict[str, Tool], name: str, arguments: dict) -> dict
def serve(tools: Sequence[Tool], requests: TextIO, answers: TextIO) -> None
```

```requires
requests: one JSON-RPC message per line, as MCP has it on stdio
nothing else writes to answers, so tools must not print
```

```ensures
every request gets one answer, in order; notifications get none
a tool that raises, a name that does not exist and wrong parameters are answers that say so
no text is much longer than LONGEST, and its start and end are kept
each answer of a tool ends with the time that the session has used (`clock.py`), also an error
returns when the input ends
```

```test
talk: (initialize, list, call, a call that raises) => four answers   # tests/test_agent.py::test_serve
```

## Implementation

By hand, as there are no Python libraries here besides the test runner, and the part of MCP that is needed is small. One call at a time: tools share cores and a worktree.
