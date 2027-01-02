---
name: spark
---

A graph in one line of text.

```py-sig
def spark(values: list[float], width: int, floor: float | None = None) -> str
```

```ensures
len(result) == max(width, 0)
each bar is the mean of as many values as any other, give or take one
```

```test
rising: ([0, 1, 2, 3], 4) => "▁▃▆█"   # tests/test_tui.py::test_text
```

## Implementation

Rates start from 0, so that a small change looks small. Edges start from the least value, as what matters is whether they still grow.
