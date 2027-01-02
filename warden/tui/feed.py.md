## Function

Reads a snapshot every five seconds, on a thread of its own: a systemd that does not answer may take half a minute, and the keys should work meanwhile.

## Interface

- `Feed(config)`, `start()`
- `latest`: the last snapshot, or None before the first
- `error`: why there is nothing newer, or empty
- `refresh()`: read now
- `text(wanted)`: of the page that is open, or None until it is read. To be called with each page that is opened, and with None once it is closed

## Implementation

The connection belongs to the thread, as sqlite wants. The thread ends with the process. A page is read before the snapshot, as somebody waits for it, and again with each snapshot.

## Assertions

- Once it is open, the store cannot be changed through this connection (`query_only`). Opening it creates what is missing, as `status` does
- No error ends the thread: the screen says what went wrong, and the next round tries again
