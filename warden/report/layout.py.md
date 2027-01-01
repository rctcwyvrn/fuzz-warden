---
name: layout
---

A report is a directory that stands on its own. The model supplies two things, the program and the changes to the library's source. Everything that nix evaluates is ours, so that a check never runs a build description that a model wrote.

```py-sig
def checked(name: str) -> str
def start(source: Path, commit: str, directory: Path, library: str) -> None
def about(directory: Path, library: str, libraries: list[str], tests: list[str] | None) -> None
def program(directory: Path, text: str, library: str, libraries: list[str], tests: list[str] | None) -> None
def difference(original: Path, changed: Path) -> str
```

```requires
start: the commit has nix/stock.nix, a function of { pkgs, dune-fuzz } that gives the libraries without patches,
  and a flake.lock with the inputs that flake.nix.in has
difference: [changed] is somewhere below the parent of [original]
```

```ensures
names of libraries are letters, digits, `_`, `-` and `.`; anything else is refused before it is written
difference is empty only if nothing changed, and fits `patch -p1`
```

```test
names: ("a) (x") => ValueError   # tests/test_report.py::test_names
difference: (a change, a new file) => patch -p1 makes one from the other   # tests/test_report.py::test_difference
```

## Implementation

`flake.nix.in` is the flake. Only the address of dune-fuzz is filled in, as inputs have to be literal. The names of libraries come from `about.json`.

It pins what the harness repository pins, with the same lock file.
