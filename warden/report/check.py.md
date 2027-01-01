---
name: check
---

A wrong claim costs the maintainers of a library time, and a model is easily convinced of its own. So what a report says about the program, the fix and the library's tests is measured here.

```py-sig
class Ran: statuses: tuple[int, ...]; output: str
class Verdict: shown: bool; before: Ran; after: Ran | None; tests: str; wrong: str; fixed: bool
def sandboxed() -> bool
def built(directory: Path, name: str) -> Path
def ran(directory: Path, name: str) -> Ran
def compare_tests(before: Ran, after: Ran) -> tuple[str, str]
def check(directory: Path, tested: bool) -> Verdict
```

```requires
directory: made by layout.start and layout.program
```

```ensures
shown only if the program fails all three times with the unpatched library
fixed only if it passes all three times with the fix, and no test that passed before fails
nothing is run outside of nix's sandbox; without one it refuses
a program that does not compile is an error, and never counts as failing
```

```test
compare_tests: (failed before in every way to run them) => they say nothing   # tests/test_report.py::test_compare_tests
check: (a program, without and with a fix) => shown, then fixed   # tests/test_report.py::test_desk
```

## Implementation

The runs are nix builds that always succeed and write down the exit status. `nix run` would be simpler, and would run the program with our rights.

The library's tests run in two ways, which `flake.nix.in` explains, and a way counts if it passes without the fix.

Without a fix, all that is known is that the program fails. It could be the program's own mistake, and the report says that there is no fix.

What is built lands in the nix store, which every user of the machine can read.
