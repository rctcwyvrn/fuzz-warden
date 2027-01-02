---
name: status
---

Says what runs, by looking and not by remembering.

```py-sig
def status(config: Config) -> str
```

```ensures
a lease whose unit has gone is DEAD, whatever the store says
a build without a manifest is named, as nothing of it is run
a target to skip that does not exist is named, so that a renamed one is noticed
cores that the gate has borrowed are counted
crashes that are not examined yet count for their lease, but are in no group
```

```test
running: (one lease) => shown   # tests/test_daemon.py::test_adopts_ends_and_drains
```

## Implementation

Changes nothing, besides creating an empty store if there is none.
