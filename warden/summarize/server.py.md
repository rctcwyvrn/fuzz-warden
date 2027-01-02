## Function

Serves `query` to the summarizer, as `develop/server.py` does with a `Bench`.

## Interface

`main()`, with the argument STATE. Speaks MCP on standard input and output.

## Implementation

The description of the tool has the tables from `store/schema.py`, so the model need not ask for them. What prints by mistake goes to standard error.

## Assertions

- It starts with the command in `summarize.py` and only the variables that `process.kept` leaves: `tests/test_servers.py`
- It dies with the session that started it
- Its only tool changes nothing
