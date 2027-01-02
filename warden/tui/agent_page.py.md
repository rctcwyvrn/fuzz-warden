---
name: agent_page
---

The latest sessions of an agent, or of a model, in full: what each cost, and why it failed.

```py-sig
def role(conn: sqlite3.Connection, config: Config, name: str) -> str
def model(conn: sqlite3.Connection, config: Config, name: str) -> str
```

```requires
config has an [agent], which has this role or model
```

```ensures
the latest first, and at most 50
```

```test
pages: (each role and model) => its sessions   # tests/test_tui_agents.py::test_pages
```

## Implementation

A role's come from the table sessions, where one that two models tried is a single row with the cost of both. A model's come from the events model_ended, so there it is one entry for each model. `api_key_file` and `base_url` are not shown.
