---
name: open_store
---

The store is the only memory of the daemon. Everything that a restart must survive is here.

```py-sig
def open_store(state: Path) -> sqlite3.Connection
```

```ensures
creates the directory, readable by the user only, and the tables if missing
two live leases never share a core
two live leases never share a target and variant
two open jobs never have the same kind, package and subject
a job has at most one attempt that has not ended
```

## Implementation

Partial unique indices enforce the last four rules, whatever the code does. Autocommit: each statement is its own transaction unless a caller begins one. Write-ahead logging lets `status` read while the daemon writes.

A crash without a group was examined and is fine. What a group holds is counted, not stored. `key` is the target's name, which outlives builds.

`reopenings` has the last attempt before a shelved job was opened again, or 0.

`requests` has the jobs that a person asked for in the chat. `chat.upto` is the last message that a reply answers.

`budget_resets` has since when a limit of a day counts anew: see `agent/window.py`.

`summaries` holds all of them; the tui shows the last.

Lease states: starting, running (verified), ending (to be stopped), ended, failed.
