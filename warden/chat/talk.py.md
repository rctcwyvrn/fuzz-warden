---
name: talk
---

The conversation between a person and the planner. It is kept in the store, so closing the tui loses nothing, and later plans read it too.

```py-sig
def say(conn: sqlite3.Connection, text: str) -> int
def reply(conn: sqlite3.Connection, who: str, text: str, upto: int) -> None
def waiting(conn: sqlite3.Connection) -> list[sqlite3.Row]
def told(conn: sqlite3.Connection) -> str
def page(conn: sqlite3.Connection) -> str
```

```requires
reply: who is planner or error, and upto is the last message that was there when the answer was begun
```

```ensures
a message waits until there is a reply with an upto of at least its number
one that came while an answer was written still waits afterwards
told has neither errors nor more than TOLD messages
events have the numbers of messages and not their text
```

```test
meanwhile: (ask, ask during the answer) => the second waits   # tests/test_chat.py::test_one_that_came_meanwhile
```

## Implementation

An error ends the waiting too. Otherwise a message that no model can answer would be tried for ever, each time for money. The person can ask again.
