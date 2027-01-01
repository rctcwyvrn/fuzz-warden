## Function

The process that Claude Code starts to reach the harness developer's tools.

## Interface

- `python -m warden.develop.server CONFIG WORKSPACE PACKAGE BASE PREFIX`, with MCP on standard input and output

## Implementation

Standard output is kept for the answers, and everything else that prints goes to standard error.

## Assertions

- Ends when Claude Code does
- Does not take the lock of the state directory: the loop that started the session holds it
