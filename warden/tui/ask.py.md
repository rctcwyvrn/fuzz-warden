## Function

Hands a message to the planner: puts it into the store, and starts `warden answer`. The only part of the tui that changes anything.

## Interface

- `Ask(config, settings: Path)`
- `send(text) -> bool`: whether it is in the store
- `resume()`: starts an answer if a message from before still waits
- `trouble() -> str`: why no answer will come, or empty

## Implementation

The answer is written by a process in a session of its own, so that closing the terminal does not end it, and the keys work meanwhile. Each message starts one: one that is at work may have looked for messages just before, and the lock of `cli/answer.py` sorts them out. What they print goes to `chat.log` in the state directory.

## Assertions

- Writes nothing but messages of the person, and starts nothing but `warden answer`
- No error ends the tui, and a message that was not stored is not lost: the caller keeps it
