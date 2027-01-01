---
name: change
---

The gate's first rule: which files an agent may change. It needs no build, so it comes before all that does.

```py-sig
@dataclass(frozen=True)
class Changed: path: str; status: str; mode: str
def changed(repository: Path, base: str, head: str) -> list[Changed]
def forbidden(change: Changed) -> str | None
def problems(changes: list[Changed]) -> list[str]
```

```requires
base, head: commits, not names of branches that may move meanwhile
```

```ensures
a planted bug that exists is never changed, removed or renamed
flake.nix, flake.lock and CLAUDE.md are never changed
no file gets in that Claude Code would take for instructions, wherever it is
no symbolic link, submodule or executable file gets in
what is not known is forbidden
a change without files is a problem
```

```test
rename: (git mv of a planted bug) => forbidden           # tests/test_gate.py::test_changed
paths: (each kind of file) => allowed or not             # tests/test_gate.py::test_forbidden
instructions: (a CLAUDE.md inside a harness) => forbidden   # tests/test_review.py::test_no_instructions_for_later_sessions
```

## Implementation

Compares the two trees, so what was done and undone in between does not show. A link could point out of the repository, which the session's file tools would then follow. `patches/` is allowed, as the plan allows patches that change no logic; whether one does is for the review to say.
