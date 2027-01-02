---
name: verify
---

Shows that new or changed fuzzers work, before they get long leases. The same checks as the daemon's.

```py-sig
def verify(config: Config, packages: list[str], variant: str = "plain") -> bool
```

```requires
no daemon uses the state directory, and no lease is live
packages: in the config; empty for all
```

```ensures
true only if every target that has this variant, and is not skipped, was seen to run more inputs
no lease is live afterwards
```

## Implementation

Uses the cores of the config, one target each, and ends a lease as soon as it is verified. Its leases count as history, so use a state directory of its own if that matters.
