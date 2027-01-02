## Function

`warden budget`: what the agents have used of their limits in 24 hours. With `--reset` it counts from now on.

## Interface

- `listing(conn, config, now: float) -> str`
- `budget(conn, config, names: list[str] | None) -> str`: None shows, an empty list resets all, and names reset these. Exits with a message for an unknown name, and then changes nothing

## Implementation

The last line has what was really spent, whatever was reset. Agents that wait notice a reset within ten minutes, when they look again.

## Assertions

- Without `--reset` it changes nothing
- No agent can call this: limits are there to hold for them
