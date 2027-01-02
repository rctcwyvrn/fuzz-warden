---
name: clock
---

A session is ended when its time is over, and its answer is lost. A model cannot plan around a limit that it does not see, so the task names it and every reply of a tool says how much is used.

```py-sig
VARIABLE: str
def rule(minutes: float, tools: bool) -> str
def started(minutes: float) -> dict[str, str]
def used(environment: Mapping[str, str] = os.environ) -> str
```

```requires
started: called when the model's program starts, for the environment of its tool server
```

```ensures
used counts from the start of the session, also if the server starts later or again
used is empty without the variable, so a server can run by hand
```

```test
replies: (a clock, a good call and one that raises) => both end with the time   # tests/test_clock.py::test_replies_say_the_time
both: (Claude Code, OpenCode) => their servers get the clock                     # tests/test_clock.py::test_servers_get_the_clock
```

## Implementation

Each model of a session has a clock of its own, as each gets the whole time.

There is no warning that grows louder near the end: the numbers are enough, and a model that is told to hurry stops too early.

Dollars are not shown. Claude Code says what it has cost only at the end.
