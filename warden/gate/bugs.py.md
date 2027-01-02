---
name: judge
---

The part of the gate that cannot be talked out of anything: what the old harness caught, the new one must catch.

```py-sig
Hunt = Callable[[list[Bug]], dict[str, Outcome]]
@dataclass(frozen=True)
class Judgement: problems: list[str]; armed: list[str]; better: list[str]
def judge(old: list[Bug], new: list[Bug], *, with_new: Hunt, with_old: Hunt, anywhere: Hunt, same: Callable[[str], bool], only_problems: bool = False) -> Judgement
```

```requires
new has every bug of old: the rule on files sees to that
with_old: the old harness, with the new planted bugs (see probe)
```

```ensures
a new bug that the new harness misses twice is a problem
an old bug that it misses twice is a problem, unless the old harness misses it too
better: new bugs that the new harness notices and the old one misses
an outcome of the old harness that was cut short never speaks for the change: it is no miss, and for an old bug a problem
with only_problems, which is for probation, it is no problem either
```

```test
untried   # tests/test_gate.py::test_judge_when_the_old_harness_could_not_be_tried
lost, unlucky, never, unarmed, better   # tests/test_gate.py::test_judge_bugs
```

## Implementation

Three bugs of `async_rpc_kernel` take a minute or more, depending on luck. Hence the second try, before a good change is refused.

Where the harness is the same, its old bugs are not hunted again, and new ones cannot be better. They are still armed.
