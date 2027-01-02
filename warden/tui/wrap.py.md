---
name: wrap
---

Breaks long text into lines.

```py-sig
def wrap(text: str, width: int) -> list[str]
```

```requires
width >= 1
```

```ensures
each line has at most `width` cells, unless a single character has more
what follows a line that was broken has its indentation
nothing that a terminal would obey is left
```

```test
breaks: (words, long words, lists, wide characters) => lines   # tests/test_tui.py::test_wrap
```

## Implementation

Not `textwrap`, which counts characters and not cells. An indentation counts up to half of the width, so that there is always room for text.
