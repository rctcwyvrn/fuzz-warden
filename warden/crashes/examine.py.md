---
name: examine
---

Everything about one saved input that its group depends on.

```py-sig
def examine(store_path: Path, fuzzer: str, location: str, operations: bool, data: bytes, hang: bool) -> Verdict
def judge(error, functions, separator: bytes | None, data: bytes, hang: bool) -> Verdict
```

```ensures
crash: it failed with one error three times, and so does the smaller input in data
unstable: three runs did not agree, or none failed
slow: it takes more than a second and fails, or more than five and passes
fine: afl-fuzz took it for a hang, but it passes in time
only a crash has functions; the others have the input as it was
```

```test
stable:        fails alike three times   => crash, shrunk
differs:       fails, passes, fails      => unstable
hang passes:   at once                   => fine
```

## Implementation

What afl-fuzz saves as a hang is often a crash that takes a few seconds, and there can be hundreds with one error. Shrinking those would take hours, and without shrinking their functions say little, so slow ones are told apart by their error only. `judge` has no processes in it, so that tests can make up the runs.
