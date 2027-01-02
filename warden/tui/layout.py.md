---
name: layout
---

Where each panel goes.

```py-sig
def layout(width: int, height: int, cores: int, agents: bool = False, only: str | None = None) -> dict[str, Box]
def spare(height: int, agents: bool = False) -> int
def small(width: int, height: int, agents: bool = False) -> bool
```

```requires
without `only`, the screen is not small
```

```ensures
the boxes cover every row but the first and the last, without gaps or overlaps
spare: the rows that all panels together do not need; negative if they do not fit
```

```test
fills: (many sizes) => every line is as wide as the screen   # tests/test_tui.py::test_fills_the_screen
```

## Implementation

Agents and models are side by side in a band of eight rows, one for each role and the borders; without an [agent] there is none. Cores get a line each, up to a third of the other rows. Events get a quarter of the rest, and the two rows of lists share what is left. Below 100 by 28, or 36 with the band, the panels would show too little, so there is one at a time.
