---
name: outcome
---

Tells an answer from a failure, and a failure from the account's limit, after which the loop waits instead of counting an attempt as failed.

```py-sig
@dataclass(frozen=True)
class Outcome: kind: str; answer: dict | None; detail: str; cost_usd: float
def outcome(output: str, exit_status: int) -> Outcome
```

```requires
output: what `claude --output-format stream-json` printed, whole or cut off
```

```ensures
kind is answered exactly if there is an answer that fits the schema
words about limits in an answer do not make it limited
```

```test
cut_off: (no result line) => failed    # tests/test_agent.py::test_outcome
limit: (429, or a message) => limited  # tests/test_agent.py::test_outcome
```

## Implementation

Claude Code checks the answer against the schema. The wording of its message for a limit is not documented, and `LIMIT` is a guess until one has been seen. If it misses, the session counts as failed, and the limit per day still holds.
