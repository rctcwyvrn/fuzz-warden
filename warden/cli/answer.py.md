---
name: answers
---

`warden answer`: a process of its own for the chat, so that a person gets an answer while the agents are busy, and also if they close the tui meanwhile.

```py-sig
LOCK: str; SECONDS: int
def answers(config: Config) -> None
```

```ensures
when it ends without an error, no message waits
two of them never answer at the same time
an error is shown in the chat too, and is not tried again
a session of its own that was left open is closed
```

```test
two: (two processes, one message) => one answer   # tests/test_chat.py::test_only_one_answers
```

## Implementation

One that finds the lock taken waits instead of leaving: the other one may have looked for messages just before the last came. It works on cores that the gate does not measure on, as `summaries` does.
