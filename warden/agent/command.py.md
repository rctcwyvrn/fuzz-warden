---
name: command
---

What a session may do is decided here, by what it is given: file tools for its own directory, and warden's tools. It has no shell.

```py-sig
def command(agent: Agent, *, system: Path, servers: Path, schema: dict, tools: Sequence[str], writes: bool, also: Sequence[Path] = (), program: str = "claude") -> list[str]
```

```requires
system: a file with the system prompt
servers: a file with the MCP configuration, whose only server is "warden"
also: directories besides the one it starts in; with writes, it can change these too
```

```ensures
no tool that runs commands or reaches the network is given
Edit and Write are there only with writes
nothing asks for permission: what is not allowed is refused
no setting, hook, skill or server of the user's is loaded
```

```test
no_shell: (writes=True) => tools are Read, Glob, Grep, Edit, Write   # tests/test_agent.py::test_command_has_no_shell
```

## Implementation

`--restricted` confines the file tools to the directory in which the session starts, and ignores the user's settings. The task itself goes through standard input, so that it does not show in the list of processes. A CLAUDE.md in the directory is still there to be read, and the harness repository has one on purpose.

There is no `--bare`: it would not read the login.
