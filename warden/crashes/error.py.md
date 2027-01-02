---
name: error_of
---

Two crashes with one cause should have one error, whatever their inputs hold. This is the first half of what makes a group; the second is in reached.

```py-sig
def error_of(store_path: Path, output: str) -> str
```

```requires
store_path: the package that printed it
output: what replay returns for an input that does not pass
```

```ensures
never empty, and at most 200 characters
raises if the fuzzer cannot say
```

```test
jsonaf: (an assertion, a phrase, a signal) => each its own line   # tests/test_crashes.py::test_error
```

## Implementation

Each fuzzer prints failures in its own way, so its `fuzz --error` reads them. It gets the output and does not run the input itself: the limits of time and memory are ours, and so is what we add about a signal. Shrinking asks again for the same output all the time, which the cache answers.

Groups are found by this text. A fuzzer that words it differently in its next version gets new groups.
