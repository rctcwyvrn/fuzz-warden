---
name: relay
---

Carries MCP stdio from OpenCode inside bubblewrap to warden's tool server outside it.

```py-sig
CLIENT: str  # python -c code run by OpenCode inside the sandbox
def ours(connection: socket.socket) -> bool
def serve(connection: socket.socket, command: list[str]) -> None
def main(argv: list[str] | None = None) -> None
```

```requires
argv: SOCKET, READY, and the command of the MCP server
SOCKET is an abstract Unix socket name, reachable in the shared network namespace without a filesystem path
```

```ensures
READY exists only once SOCKET is listening
only processes of our own user get a server: every user can see and reach an abstract socket
each connection gets a server process in this relay's process group
when either side closes, the other closes and the server is waited for or killed
```

```test
relay: (echo server) => the client reads back what it sent   # tests/test_opencode.py::test_relay
```

## Implementation

The tool server must stay outside the sandbox: `build`, `fuzz`, `planted` and `check` use nix, git and systemd user units, and the developer commits to the harness repository. OpenCode's own file access stays confined by bubblewrap and its permission rules. A new connection starts a fresh server, as a restarted MCP client would expect.
