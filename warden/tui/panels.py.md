---
name: panels
---

What each panel says: a line for each core, target, group of crashes, job, finding or event.

```py-sig
PANELS: dict[str, Callable[[Snapshot, float, int], list[Line]]]
def ids(s: Snapshot, name: str) -> list[int | str]
```

```requires
each name but crashes, which are the groups, is a field of Snapshot
```

```ensures
ids has one for each line, in the same order, and no two alike
```

```test
all: (a store that is made up) => each thing is shown   # tests/test_tui.py::test_shows_everything
ids: (each panel) => as many as lines   # tests/test_tui.py::test_every_page
```

## Implementation

The order of `PANELS` is that of the keys 1 to 6 and of tab. Narrow screens lose the graphs first, then long words, as the name of a target matters more. Adding a panel needs a place in `layout.py`, and a text in `page.py`.
