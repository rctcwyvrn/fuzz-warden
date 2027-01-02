---
name: file
---

The unit that runs a command of warden for weeks: the daemon, the agents or the summaries.

```py-sig
ROOT: Path  # this checkout
LOCKS: dict[str, str]  # by command
def name(config: Config, which: str) -> str
def quoted(argument: str) -> str
def text(which: str, settings: Path, nix_shell: str, root: Path = ROOT) -> str
```

```requires
settings and root are absolute
```

```ensures
two configurations with different unit prefixes get different units
no path is changed by systemd or the shell, whatever characters it has
```

```test
text: (odd characters) => systemd reads them as they are   # tests/test_service.py::test_odd_paths
```

## Implementation

`nix-shell` is named by its place in the system's profile and not in the store, so that it survives an update. PATH is that of the user's systemd, where the agents find `claude`.

Fuzzers are units of their own, and not in this one, so they outlive it. It starts again after a failure, but not after `stop`.
