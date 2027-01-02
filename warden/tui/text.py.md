---
name: text
---

Styled text that fits a number of cells, and short forms of numbers and times.

```py-sig
def fit(line: Line, width: int) -> Line
def apart(left: Line, right: Line, width: int) -> Line
```

```ensures
the result has exactly `width` cells, also with characters that are two cells wide
nothing that a terminal would obey is left
```

```test
cut: (4 cells into 3) => an ellipsis   # tests/test_tui.py::test_text
```

## Implementation

Fuzzers and models wrote much of what is shown, so whatever cannot be printed becomes a space. `apart` cuts the left side, and gives up on the right edge only if fewer than 12 cells are left for it.
