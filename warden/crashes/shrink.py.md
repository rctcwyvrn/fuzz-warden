---
name: shrink
---

What a failure does not need hides what it does need: before shrinking, nearly every crash reaches code of its own. Small examples are also easier to triage.

```py-sig
def fewest(items: Sequence, same: Callable[[Sequence], bool]) -> Sequence
def shrink(data: bytes, separator: bytes | None, same: Callable[[bytes], bool], seconds: float) -> tuple[bytes, bool]
```

```requires
same(data) holds
separator: what stands between operations, or None if the target takes none
```

```ensures
same holds for the result, which is no longer than data
if the second is true, no single byte of it can be removed, or almost: removing from a later operation may have
made room in an earlier one
it starts no new attempt after the given seconds
```

```test
bytes:     (b"xxaxxbxx", same = has a and b)   => (b"ab", true)
records:   whole operations go, then bytes within the others; the separators between them stay
no time:   (seconds = 0)                       => (data, false)
```

## Implementation

It removes ever smaller runs. Bytes within operations matter for groups: what an operation does not need still reaches code. afl-tmin does not know about operations, nor does it check that the failure stays the same.
