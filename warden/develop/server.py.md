## Function

The process that Claude Code starts to reach the harness developer's tools.

## Interface

- `python -m warden.develop.server CONFIG WORKSPACE PACKAGE BASE PREFIX`, with MCP on standard input and output

## Implementation

Standard output is kept for the answers, and everything else that prints goes to standard error.

## Assertions

- Starts with the command in `session.py` and only the variables that `process.kept` leaves: `tests/test_servers.py`
- Ends when Claude Code does
- Fuzzes only on the agent's cores
- Does not take the agent's lock: the loop that started the session holds it
