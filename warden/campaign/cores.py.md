---
name: Cores
---

Short campaigns run several at once, in threads, and never two on one core: that would halve their speed and spoil comparisons.

```py-sig
class Cores:
    count: int
    def __init__(self, cores: Sequence[int])
    def one(self) -> Iterator[int]   # a context manager
```

```requires
nobody else uses these cores: the caller holds the lock of the state directory
```

```ensures
a core is lent to one at a time, and given back also after an exception
```

```test
return: (an exception within) => the core is free again   # tests/test_gate.py::test_cores
```

## Implementation

`one` waits until a core is free, without a limit, as every campaign has one. Whoever holds a core must not wait for another thread that needs one.
