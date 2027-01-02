---
name: gate
---

What stands between an agent's change and main, in place of a person's review. It measures, and no model has a say in it. The review of the diff by a second model comes on top, and can only refuse.

```py-sig
@dataclass(frozen=True)
class Verdict: problems: list[str]; better: list[str]; passes: bool
def compare_package(config, package: str, old: Path | None, new: Path, seconds: float, files=frozenset()) -> list[Comparison]
def conclude(comparisons: list[Comparison], judged: Judgement, same: Callable[[str], bool]) -> Verdict
def gate(config, base: str, head: str, *, compare_seconds=60, hunt_seconds=300, say=...) -> Verdict
```

```requires
the caller is `apart`, and has perhaps `borrowed` more cores, so that all of config.cores are free
base: what main is now, or the verdict says nothing about the merge
```

```ensures
passes only if there is no problem and the change is good for something
good for something: it notices a planted bug that no target of the old harness notices, reaches at least FEWEST_BRANCHES of the library that no old target reached, or plants a bug that shows that an existing check can fail
files of the harness never count as the library, wherever the package puts them, in the old build or the new one
a target that is gone is a problem, also one that the settings skip
other than that, targets that the settings skip count neither for nor against a change
problems are written for whoever made the change
```

```test
copy: (a new target like an old one) => no gain   # tests/test_gate.py::test_a_copy_is_nothing_new
stand_in: (only files that are the harness's own) => no gain   # tests/test_gate.py::test_own_files_are_no_gain
conclude: (gains, problems, nothing) => passes, refused, refused   # tests/test_gate.py::test_conclude
skip: (a target that reaches nothing, and is skipped) => not measured   # tests/test_gate.py::test_skipped_targets_do_not_count
```

## Implementation

Each core measures one thing at a time, so the time that it takes depends on their number: with one core, a harness with 5 targets and 13 planted bugs can take more than an hour.

The cheapest checks come first, and the first step with a problem ends it: files, evaluation, build, comparison, planted bugs.

Limits that are known: a check that was made weaker shows only if a planted bug was there for it, so a harness without planted bugs is hardly protected. Lost branches are not a problem by themselves, since a harness may give up one thing for another.

In `new_bugs`, a package that has none in the store's settings is refused: nobody has said how to run it.
