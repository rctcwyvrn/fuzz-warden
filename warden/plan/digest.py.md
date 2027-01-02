---
name: digest
---

What the planner reads. It holds numbers and earlier results, so that the planner's choice rests on what was measured and not on what it remembers.

```py-sig
def digest(conn, config: Config, now: float | None = None) -> str
```

```requires
config.agent is set
```

```ensures
every package of the settings has a section
skipped targets are named as such, without numbers
long reasons are cut, so that it stays short; they start with what decided (`loop/turn.py`)
```

```test
digest: (a target with samples) => hours, edges, and since when there was nothing new   # tests/test_agents.py::test_digest
refused: (a long summary, and an objection) => the objection is there   # tests/test_review.py::test_turn_needs_both
```

## Implementation

Edges are AFL++'s, which include the harness. That does for one question only: whether a target still finds anything. They are not comparable between targets or builds.
