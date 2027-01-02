---
name: sheet
---

Draws a page over the panels.

```py-sig
def sheet(view: View, text: str | None, width: int, height: int) -> list[Line]
def length(text: str, width: int) -> int
```

```requires
view.page is not None
```

```ensures
there are `height` lines of `width` cells each
length is the number of lines that the page has at this width
```

```test
fills: (each page, scrolled too far) => exactly filled   # tests/test_tui.py::test_every_page
```

## Implementation

A page that got shorter, or a screen that got larger, can leave `view.top` too far down, so it is limited here too.
