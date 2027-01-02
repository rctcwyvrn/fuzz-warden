---
name: page
---

One thing of a panel in full: a job with its attempts, a finding with its report, a group of crashes, an event, the latest sessions of an agent or a model, or the latest leases of a target.

```py-sig
def page(conn: sqlite3.Connection, config: Config, panel: str, item: int | str) -> str
```

```requires
item is one of `ids(snapshot, panel)`, of any snapshot so far; or panel is "status", for the banner, or "chat"
```

```ensures
what has gone since the snapshot is said, and is no error
nothing is changed
```

```test
all: (each line of each panel) => its text   # tests/test_tui.py::test_every_page
```

## Implementation

Those of agents and models are in `agent_page.py`. Jobs and findings read as in `warden jobs N` and `warden findings N`, from the same functions. A core shows the target that it runs now. Groups of crashes can go, as two may be joined; jobs, findings and events never do.
