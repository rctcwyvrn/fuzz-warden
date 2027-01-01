---
name: replay
---

Runs a saved input once more, with limits, and says whether it passes.

```py-sig
def replay(store_path: Path, fuzzer: str, location: str, crash: Path, environment: dict[str, str] | None = None) -> tuple[bool, str]
```

```ensures
the first is true only if the fuzzer exited with 0
the second is everything that it printed, and the signal if one killed it
it takes at most 30 s and 8 GB of address space
```

## Implementation

Runs in the sandbox. The exit status decides: a replay that was killed prints the same as one that passes.
