---
name: nix
---

Several nix commands at once compete for the cache of nix's fetcher, and one of them gives up with "SQLite database is busy". That says nothing about the build, and must not be taken for a harness that does not build.

```py-sig
def nix(*args: object) -> subprocess.CompletedProcess[str]
```

```ensures
another failure is returned at once
a busy database is tried again, for about half a minute in all
```

```test
busy: (busy twice, then fine) => fine; (an error) => one try   # tests/test_gate.py::test_nix_is_busy
```

## Implementation

Every call of nix in warden goes through here, so what it prints is never shown while it runs.
