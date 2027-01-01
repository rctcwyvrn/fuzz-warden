---
name: observe
---

Measures a fuzzer now: from systemd, /proc, and what it wrote.

```py-sig
def observe(unit_name: str, stats_path: Path) -> Observation
```

```ensures
stats is empty unless a process of this unit wrote them
```

```test
old_stats: (a hung fuzzer after a good lease) => no stats   # tests/test_faults.py::test_old_stats_do_not_count
```

## Implementation

Whether the sequence mutator is active is read from afl-fuzz's memory map, since its stats mention the mutator only with `-J`.
