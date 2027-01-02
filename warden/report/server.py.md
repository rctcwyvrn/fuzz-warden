# server.py

## Function
Serves a `Desk` to a session, as `develop/server.py` does with a `Bench`.

## Interface
`main()`, with the arguments REPOSITORY BASE HOME. Speaks MCP on standard input and output.

## Implementation
Takes no settings: the reporter starts no fuzzer. What prints by mistake goes to standard error.

## Assertions
- It starts with the command in `report.py` and only the variables that `process.kept` leaves: `tests/test_servers.py`.
- It dies with the session that started it.
- Only answers reach standard output.
