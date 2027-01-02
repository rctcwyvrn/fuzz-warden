## Function

A lease is a fuzzer on a core for a while. This starts, watches and ends them.

## Interface

- `start(conn, config, candidate, cpu) -> id`
- `watch(conn, config, lease, manager)`: one look at a live lease, a row of `LIVE`
- `finish(conn, config, id, state, reason)`: stops the unit, then frees the core
- `directory(config, store_path, key)`: where a campaign lives
- `LENT`: the reason of a lease that ended because the gate borrowed its core, which is no failure
- `LIVE`: the query for live leases, with their targets and builds

## Implementation

A lease is in the store before its unit exists, so a crash in between leaves a lease whose unit is gone, and never an unknown fuzzer. It becomes `running` only after its run count has grown between two looks. A package's own `min_stability` and `environment` take the place of the general ones. `finish` can take 30 s for a frozen fuzzer, and the other leases wait for it. A build without a manifest cannot be checked, so its lease is ended, without blame. A restart of systemd ends leases without blame, so that reboots do not lead to quarantine.

## Assertions

- A campaign's directory depends on the store path, so that another binary never resumes it
- A core is free only after its unit is seen to have ended
- `running` is never set without measured progress
- Only the holder of the daemon's lock calls these
