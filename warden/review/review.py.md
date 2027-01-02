---
name: review
---

The gate measures, and so it misses a check that was weakened where no planted bug is. A second model reads the change for that. It can refuse what the gate let through, and never the other way round.

```py-sig
@dataclass(frozen=True)
class Review: outcome: Outcome; objections: list[str]; passes: bool
def review(conn: sqlite3.Connection, config: Config, attempt: int, base: str, head: str, program: str | None = None) -> Review
```

```requires
base and head are commits of config.source
the gate has passed the change: a review costs a session
```

```ensures
passes only if the session answered, without objections
a change that is too long to read, or not text, is refused, and no session starts
the reviewer has no tools but reading, in a copy of both versions
```

```test
review: (no objections) => passes; (an objection) => its text; (no answer) => does not pass   # tests/test_review.py::test_review
long: (a huge change) => refused, without a session   # tests/test_review.py::test_too_long
```

## Implementation

The reviewer is not shown the developer's summary. It would be told what the change is meant to do, by the one who wants it merged.

`brief.md` is its system prompt. The kinds of objection are in the schema and in the brief: change both together.
