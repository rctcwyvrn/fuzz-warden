---
name: at_bench
---

The developer, the reverse engineer and triage all look at one package with the same tools. They differ in their brief, their answer, and whether edits count.

```py-sig
def listed(**fields: dict) -> dict
def sweep(prefix: str) -> None
def at_bench(conn, config: Config, settings: Path, *, role: str, package: str, attempt: int, base: str, brief: Path,
             task: Callable[[Workspace], str], schema: dict, writes: bool, saved=(), files: str | None = None, keep=..., program=None) -> tuple[Outcome, Workspace | None]
```

```requires
the caller is `apart`
settings: the file that config was read from
base: a commit of config.source that has the package
files: a commit with the same packages, such as base with an earlier change
```

```ensures
when it returns, no fuzzer of the session runs
no workspace if the harness does not build
[saved] can be replayed by name
the files are those of [files] if it is given; the library is always from base, and changes count from base
keep is called once for each model that gave no answer, with its workspace as it left it; once more, and harmless, if no model could start
the second model of a session gets a new workspace, and no fuzzer of the first one runs
```

```test
develop: (a program that edits a file) => its files are in the workspace   # tests/test_develop.py::test_develop
reset: (Claude edits a file and is limited) => the next model sees the file as it was   # tests/test_develop.py::test_next_model_starts_anew
```

## Implementation

The tools run in a process of their own, which Claude Code starts. It reads the settings file again, so settings that were changed in memory do not reach it.
