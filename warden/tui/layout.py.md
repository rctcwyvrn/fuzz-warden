---
name: layout
---

Where each panel goes.

```py-sig
def layout(width: int, height: int, cores: int, only: str | None = None) -> dict[str, Box]
def small(width: int, height: int) -> bool
```

```requires
without `only`, the screen is not small
```

```ensures
the boxes cover every row but the first and the last, without gaps or overlaps
```

```test
fills: (many sizes) => every line is as wide as the screen   # tests/test_tui.py::test_fills_the_screen
```

## Implementation

Cores get a line each, up to a third of the height. Events get a quarter of the rest, and the two rows of lists share what is left. Below 100 by 28, six panels would show too little, so there is one at a time.
