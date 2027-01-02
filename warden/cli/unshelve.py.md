## Function

`warden unshelve`: lists the jobs that are shelved, with the last reason. With numbers, lets the agents try these again.

## Interface

- `listing(conn) -> str`
- `unshelve(conn, numbers: list[int], because: str | None) -> str`: exits with a message, and changes nothing, if there is no reason or one of the jobs cannot be opened

## Implementation

The reason is required, as the next agent reads it beside the earlier failures: without it, these say that the tools are missing or that the gate refuses.

## Assertions

- Without numbers it changes nothing
- Can run beside the agents
- Reasons can describe unreported bugs, so they go to the terminal and the store only
