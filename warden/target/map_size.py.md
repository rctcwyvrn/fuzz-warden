---
name: map_size
---

The size that AFL++'s map must have, computed from the binary alone. If afl-fuzz reports another, counters or states are missing.

```py-sig
def section_size(path: Path, wanted: str) -> int
def map_size(fuzzer: Path) -> int
```

```requires
fuzzer: a 64-bit little-endian ELF file, built by dune-fuzz
```

```ensures
equals total_edges in fuzzer_stats
```

```test
jsonaf: (fuzz_json_text) => 53175   # tests/test_pure.py::test_discover
```

## Implementation

The same sum as in dune-fuzz's `tests/check.sh`: four bytes per counter, AFL++'s 5 and the 4096 states. If the driver's number of states changes, this has to follow; every launch would fail until then.
