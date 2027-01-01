---
name: probe
---

Whether the old harness would have noticed a new planted bug shows if the change is good for anything. This makes the commit to build that from.

```py-sig
def probe(repository: Path, base: str, head: str) -> str
```

```requires
head has a directory planted
```

```ensures
neither the working tree, the index nor any branch changes
```

```test
probe: (base with harness 1, head with harness 2 and a bug) => harness 1 and the bug   # tests/test_gate.py::test_probe
```

## Implementation

Uses an index of its own. nix builds from a commit that no branch has; git removes it some weeks later.
