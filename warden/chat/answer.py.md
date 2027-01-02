---
name: answer
---

The planner's side of the chat: one session for all messages that wait. It can look up everything that the summarizer can, and add and withdraw jobs.

```py-sig
def limited(config: Config) -> Config
def act(conn: sqlite3.Connection, config: Config, answer: dict) -> list[str]
def answer(conn: sqlite3.Connection, config: Config, program: str | None = None) -> Outcome | None
```

```requires
config.agent is set, and the caller holds the lock of the chat
```

```ensures
afterwards, none of the messages that waited at the start waits any more, whether there was an answer or not
the jobs that it adds go before all that nobody asked for
what the reply says of jobs is what really happened to them
the session's file tools cannot write, and its query tool only reads
it does not use up a session of the planner or the workers, but its cost counts for its model
```

```test
asked: (a question and a request) => a reply, a job and a withdrawn one   # tests/test_chat.py::test_answer
failed: (a session without an answer) => an error that the person sees   # tests/test_chat.py::test_no_answer
```

## Implementation

Sessions cannot be resumed, so each gets the conversation again. The role "chat" is not in `model.ROLES`, as settings without it must stay valid: `limited` gives it the planner's models. The limits here are low because a person waits, and `usd_a_day` still holds.

The harnesses are exported from the tip of the agents' branch. `up_to_date` would move that branch, which only the agent loop may do.
