---
name: agent_panels
---

What the panels of the agents say: a line for each role, and one for each model.

```py-sig
def roles(a: Agents | None, now: float, width: int) -> list[Line]
def models(a: Agents | None, now: float, width: int) -> list[Line]
def note(a: Agents | None, panel: str) -> Line
```

```ensures
without agents there are no lines
note is empty for all other panels; for the agents it says if no loop runs
```

```test
all: (a store that is made up) => each thing is shown   # tests/test_tui_agents.py::test_panels
```

## Implementation

For a role: what it does, jobs that wait for it, its primary model and then the fallback, and how its last session ended. The model at work is green. For a model: dollars of 24 hours, with the limit if it has one, then how many sessions it answered (✓), failed (✗) and had to leave because of a limit (!).

Below 60 cells the last session and the name that the provider gives the model go first. Both are on the page that enter opens.
