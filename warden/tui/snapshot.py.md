---
name: snapshot
---

Everything that the screen shows, read at one time.

```py-sig
def read(conn: sqlite3.Connection, config: Config) -> Snapshot
```

```ensures
targets are those of the latest build of each package, and unfit if that has no manifest that can be used
jobs: what is done now, then what waits in the order in which the agents take it, then the latest first
agents is None without an [agent] in the settings, and banner without an [agent.summary]
sessions: without those of the summarizer and the chat, which are processes of their own
groups, findings and events: the latest first
```

```test
made_up: (a store that is made up) => what is in it   # tests/test_tui.py::test_snapshot
old_build: (no manifest) => "build it again"    # tests/test_tui.py::test_a_build_without_a_manifest
```

## Implementation

`heard` is the last sample or start of a lease, which is the closest to a sign of life that the daemon leaves in the store. `usd` adds up what the programs report for all models, unlike the limit `usd_a_day`, which is for OpenCode only. A session that is open may belong to an agent loop that died: the next loop closes it.
