---
name: banner
---

What a model wrote about the campaign (`summarize/`), above all panels, and how far it can be believed.

```py-sig
@dataclass(frozen=True)
class Banner: at: float | None; health: str; headline: str; text: str; stale: float; writes: bool; failed: str | None
def banner(conn: sqlite3.Connection, config: Config) -> Banner | None
def lines(b: Banner | None, now: float, width: int, room: int) -> list[Line]
def page(conn: sqlite3.Connection) -> str
```

```requires
room: how many rows the panels can do without, or 1
```

```ensures
None without an [agent.summary]
lines: at most room, and at most the headline and MOST more; each is as wide as the screen
a summary older than two intervals is called stale, and loses its colour
a last try that failed is said, also while an older summary is shown
```

```test
room: (a long text, on a high and on a low screen) => five lines, or the headline   # tests/test_tui_banner.py::test_as_much_as_fits
itself: (none yet, old, being written, failed) => said   # tests/test_tui_banner.py::test_what_it_says_of_itself
```

## Implementation

It is no panel: it has no number and no cursor, so the keys of the others stay as they were. `s` opens the latest summaries in full.

A session that was left open by a process that died looks like one that writes. The summary gets stale then, which is what tells.
