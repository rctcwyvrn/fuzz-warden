## Function

The loop that looks at every lease and fills free cores.

## Interface

- `tick(conn, config)`: one round
- `run(config, interval, hours)`: rounds until SIGTERM or SIGINT
- A file `drain` in the state directory ends all leases, and no more start

## Implementation

Everything is read from the store and from systemd in each round. When it stops, fuzzers go on, and the next daemon adopts them. If systemd fails to answer, the round is given up and recorded.

## Assertions

- Nothing that matters is kept only in memory
- At most one runs per state directory
- No LLM, and no network
