---
name: view
---

What the person looks at, and what each key does to it.

```py-sig
def press(view: View, key: str, ids: list, room: int, names: Sequence[str] = NAMES) -> View | None
def turn(view: View, key: str, count: int, room: int) -> View
def follow(view: View, old: dict[str, list], new: dict[str, list]) -> View
```

```requires
press: no page is open, the focus is one of names, and ids are those of the panel in focus
turn: a page is open that is not the chat (`chat.py`), and count is the number of its lines
```

```ensures
press gives None only for q; on a page, q goes back
the cursor is on a line, or 0 if there is none
s opens the page of the banner and c the chat, wherever the focus is
an unknown key, or the number of a panel that is not in names, changes nothing
follow keeps a cursor on its thing if that is still there, and one at the top at the top
```

```test
keys: (each key) => the view after it   # tests/test_tui.py::test_keys
pages: (each key) => the page after it  # tests/test_tui.py::test_page_keys
follows: (new lines above) => the same thing   # tests/test_tui.py::test_cursor_follows_its_thing
```

## Implementation

Each panel keeps its cursor while another has the focus. Cursors are line numbers, which `follow` corrects whenever there is a new snapshot. One at the top does not move, so that whoever watches sees what is new.
