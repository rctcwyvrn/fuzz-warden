---
name: sandbox
---

A harness is a program, and an agent writes it. Until a change is merged, its fuzzers run in here.

```py-sig
def sandbox(command: Sequence[str | Path], writes: Path) -> list[str]
```

```requires
command: a program in the nix store, by its full path, with what it needs in PATH also from there
writes: the one directory that it may change
```

```ensures
no network besides a loopback of its own
of the disk, it sees the nix store, read-only, and writes
the user's files, sockets and running services cannot be reached
```

```test
inside: (reads home, connects, writes) => refused, refused, works   # tests/test_develop.py::test_sandbox
```

## Implementation

Processes keep their numbers, as AFL++ writes its own into its stats and warden compares it with what systemd says. So the processes of other programs can be seen in /proc, but of the user's own, reading their memory or environment needs rights that a new user namespace does not have.
