---
name: sandbox
---

The bubblewrap command and environment that confine an OpenCode fallback session.

```py-sig
HOME: str
IPC: str
def environment(base: dict[str, str], key: str) -> dict[str, str]
def arguments(session, scratch: Path, command: list[str]) -> list[str]
```

```requires
scratch: a directory for this session's home and /etc/opencode
base: the kept environment that Claude sessions get
key: the Tinfoil API key read from config.agent.fallback.api_key_file
```

```ensures
OpenCode sees only /nix/store, a few /etc entries, /bin, /usr, /proc, /dev, an empty /tmp, a private HOME, and the session directory and also paths
the session directory and also paths are read-only unless session.writes
no variable of the warden environment besides the kept ones and the fallback's own reaches OpenCode
```

```test
writes: (writes=True/False) => bind or ro-bind for the session paths   # tests/test_fallback.py::test_sandbox_arguments
```

## Implementation

The tool server cannot live inside this sandbox: build and checking need nix, git and systemd, which also need parts of the host that would undo the confinement of the files. `relay.py` bridges its stdio over an abstract Unix socket, shared by the network namespace but not a file in the sandbox. The XDG tree and HOME are inside the sandbox, so the user's own OpenCode config and accounts are not seen. `/etc/opencode/opencode.json` is the managed config, which outranks project config in the harness repository.
