---
name: carry
---

A changed harness is another binary, and never resumes the old campaign. Without this, every merged change would throw away days of fuzzing. So the inputs are run with the new fuzzer, and those that it takes to cover the same again are where it starts.

```py-sig
def showmap(store_path: Path) -> Path
def saved(campaign: Path) -> list[Path]
def smallest(maps: dict[Path, frozenset[str]]) -> list[Path]
def choose(config, package: str, target: Target, store_path: Path, files: list[Path], into: Path) -> int
def carry(conn, config, package: str, targets: list[Target], store_path: Path) -> None
```

```requires
the new build is not registered yet
```

```ensures
the old campaign is only read
a target keeps its inputs as long as its file and name stay the same
a campaign that has begun is left alone, as after a revert
it takes at most SECONDS for each target, and a failure is logged and stops nothing
```

```test
smallest: (one file covers two others) => it is not kept if the small ones do it   # tests/test_carry.py::test_smallest
carry: (a campaign, then a changed harness) => the next lease starts from its inputs   # tests/test_carry.py::test_carry
```

## Implementation

The same bytes can mean something else to a changed generator. That is no problem: coverage is measured with the new one, so only what still does something is kept.

What the variant `values` saves for passing a comparison, without reaching anything new, is lost.
