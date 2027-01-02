---
name: frame
---

Draws the whole screen, as lines of styled text and without a terminal.

```py-sig
def frame(s: Snapshot | None, view: View, now: float, error: str, width: int, height: int,
          text: str | None = None) -> list[Line]
def above(s: Snapshot, now: float, width: int, height: int) -> list[Line]
def places(s: Snapshot, view: View, width: int, height: int) -> dict[str, Box]
```

```ensures
there are `height` lines of `width` cells each
the cursor of the panel in focus is in view
the banner never takes a panel off the screen
an error, or a snapshot older than 20 s, is said in the header
```

```test
fills: (many sizes) => exactly filled      # tests/test_tui.py::test_fills_the_screen
old: (an hour later) => "1h old"           # tests/test_tui.py::test_old_news_is_marked
cursor: (first, middle, last) => in view   # tests/test_tui.py::test_cursor_stays_in_view
```

## Implementation

An open page, or the chat (`chat.py`), takes the place of the banner and all panels; the header stays. Whether all panels are shown depends on the screen alone. The banner then gets the rows that they do not need, and otherwise one; below LOW rows there is none. `places` shifts the boxes below it. Panels scroll only as far as the cursor needs, which keeps the offset out of the view. The daemon's silence is red only while cores are leased: without leases it has nothing to write. Sessions that are open while no agent loop runs are red too: it died, and the next one closes them.
