---
name: read_stats
---

Parses `fuzzer_stats`.

```py-sig
def read_stats(path: Path) -> dict[str, str]
def percent(text: str) -> float
```

```ensures
empty if the file is missing or only half written
```

```test
half: (cut off) => {}   # tests/test_pure.py::test_half_written_stats
```

## Implementation

Says nothing about whose stats these are: a campaign keeps the file of its last lease. `observe` checks that.
