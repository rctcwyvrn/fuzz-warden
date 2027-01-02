---
name: facts
---

What the summarizer reads first. It has what the planner's digest lacks: whether everything runs, what waits for what, and why attempts failed.

```py-sig
def at_work(conn, config: Config, now: float) -> list[str]
def attempts(conn) -> list[str]
def facts(conn, config: Config, now: float) -> str
```

```requires
config.agent is set
```

```ensures
it says if the agent loop does not run, if no job may start and why, and if the agent's branch is not at its copy
the last summary is in it, so that the next one can say what has changed
long reasons are cut
```

```test
facts: (a failed attempt, no loop, no sessions left) => all three are told   # tests/test_summarize.py::test_summarize
```

## Implementation

A push that fails is only in the journal, which the summarizer does not read. So the tip of the branch is compared with what was pushed last.

The states of roles and models are those of the tui (`tui/agents.py`), so that the banner and the panels do not contradict each other.
