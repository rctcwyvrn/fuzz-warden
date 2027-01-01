---
name: problems
---

Decides from a measurement whether a fuzzer does what it was started for. AI-run campaigns fail here most often: dead fuzzers that are reported as running, modes that are not on, old binaries.

```py-sig
def problems(seen: Observation, expected: Expected) -> list[str]
```

```ensures
empty if nothing is known to be wrong, which is not yet a proof that it works
```

```test
each_fault: (a launch broken in one way) => that problem   # tests/test_faults.py
```

## Implementation

A pure function. Progress needs two measurements, so `lease.watch` checks that. Runs on every round and not only at the launch, so stability that drops later ends the lease too.
