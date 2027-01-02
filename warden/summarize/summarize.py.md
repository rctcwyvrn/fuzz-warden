---
name: summarize
---

One session that says how the campaign goes, for a person who only glances at it. It may read everything and change nothing.

```py-sig
SERVER: str; HEALTH: tuple[str, ...]
def limited(config: Config) -> Config
def summarize(conn: sqlite3.Connection, config: Config, program: str | None = None) -> Outcome
```

```requires
config.agent.summary is set
```

```ensures
a row in summaries if and only if the session has answered
the session's file tools reach the state directory, the harnesses and warden's source, and cannot write
it keeps to the limits in [agent.summary], and its cost counts for its model
```

```test
summarize: (a program that answers) => a row; its task has the failed attempt   # tests/test_summarize.py::test_summarize
```

## Implementation

The brief limits the rounds of calls. Without that, DeepSeek read warden's source for 24 rounds, and was ended at its limit without an answer.

The role "summarizer" is not in `model.ROLES`, as settings without it must stay valid. `limited` adds it for this one session.

The model sees unreported bugs, as that of triage does. What it writes stays in the store.
