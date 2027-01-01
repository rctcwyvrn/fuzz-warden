---
name: compare
---

Judges a target by measurements of the old and the new harness. Pure, so that the rules can be tested without a fuzzer.

```py-sig
@dataclass(frozen=True)
class Comparison: problems: list[str]; gained: frozenset[str]; lost: frozenset[str]
def compare(key: str, old: Sequence[Measurement], new: Sequence[Measurement]) -> Comparison
```

```requires
new: at least one; two or more of each, or chance decides what is gained
```

```ensures
gained: reached by every new run and by no old one
lost: reached by every old run and by no new one
a failure that the old harness has too is no problem
less than half the speed is a problem
```

```test
noise: (branches that only some runs reach) => neither gained nor lost   # tests/test_gate.py::test_compare
```

## Implementation

Two runs of the same fuzzer never reach quite the same. With two of each, chance still makes a gain now and then, so the gate asks for more than one branch.

A new failure may be a real bug in the library, which is what all this is for. It still stops the change: somebody has to look first, and a harness that fails all the time finds nothing else.
