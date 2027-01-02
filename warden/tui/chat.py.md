---
name: chat
---

The page on which a person talks to the planner: the conversation, and below it what is being written.

```py-sig
KEYS: str
def entry(view: View, width: int, height: int) -> list[Line]
def chat(view: View, text: str | None, width: int, height: int) -> list[Line]
def write(view: View, key: str, text: str | None, width: int, height: int) -> View
```

```requires
view.page is view.CHAT
```

```ensures
chat gives height lines of width cells
the latest message and the end of what is written are in view, unless somebody scrolls back
every printable character is written, also those that are keys of the panels
esc keeps what is written for the next time
```

```test
keys: (each key) => the view after it   # tests/test_tui_chat.py::test_keys
fills: (many sizes) => exactly filled   # tests/test_tui_chat.py::test_fills_the_screen
```

## Implementation

On this page `view.top` counts from the bottom, as what is new comes there. Enter is left to `screen.py`, as sending touches the store. There is no moving within the text: only its end can be changed.
