---
name: replay
---

Runs a saved input once more, with limits, and says whether it passes.

```py-sig
def replay(store_path: Path, fuzzer: str, location: str, crash: Path, environment: dict[str, str] | None = None) -> tuple[bool, str]
```

```requires
store_path: a package with a manifest
```

```ensures
the first is true only if the fuzzer exited with 0
the second is everything that it printed, and the signal if one killed it
it takes at most 30 s, and 8 GB of address space unless the package limits memory itself
```

```test
limits: (packages that do and do not limit memory) => only the second has a limit   # tests/test_manifest.py::test_who_limits_memory
```

## Implementation

Runs in the sandbox. The exit status decides: a replay that was killed prints the same as one that passes.

A limit of address space counts what is reserved, and AddressSanitizer reserves terabytes: it would end every replay with SIGABRT, which looks like a crash. Packages that use it limit what is really used, and say so with `limits_memory` in the manifest. Warden has to believe them.
