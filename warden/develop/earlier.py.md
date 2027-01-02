---
name: earlier
---

Lets an attempt go on from the change of the one before, whether that was refused or its session ended too early. Without it, one narrow objection would throw away a change that took an hour to make and another to measure.

```py-sig
@dataclass(frozen=True)
class Earlier: attempt: int; became: str; diff: str; files: str | None
def earlier(source: Path, attempts: Sequence[sqlite3.Row], base: str) -> Earlier | None
def told(change: Earlier) -> str
```

```requires
attempts: of one job, the oldest first, as jobs.changes gives them
the commit of an attempt has one parent, which is the base that it was made from
```

```ensures
files is a child of base, with the change and everything that base has gained since
files is None if the change conflicts with base, or touches what the gate forbids
told says if the change was refused, never finished, or interrupted after it was handed in
None if no attempt left a commit, if the commit is not in the repository, or if base has the change already
no branch and no working tree changes
```

```test
fits: (main has moved on) => both are in files               # tests/test_earlier.py::test_goes_on
reverted: (the change was merged and reverted) => it is back # tests/test_earlier.py::test_after_a_revert
conflict: (main changed the same line) => only the diff      # tests/test_earlier.py::test_does_not_fit
unfinished: (no answer) => the text says that nobody judged it   # tests/test_earlier.py::test_says_what_became_of_it
forbidden: (the change has a CLAUDE.md) => only the diff     # tests/test_earlier.py::test_does_not_fit
```

## Implementation

The merge base is always given. After a revert, the change is an ancestor of the branch, and git would take the revert for the newer wish.

The gate and the bench compare with base, not with files. So the earlier change counts as part of the new one, and the gate and the review judge it again as a whole.

A change that is handed in again as it was goes through the gate again. That is not refused here, because sometimes it is right: the review may have failed to take place, or the gate had a mistake and somebody opened the job again.

The diff is cut in the middle if it is long. The files have all of it, unless it does not fit.
