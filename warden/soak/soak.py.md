## Function

Tests the daemon for a long time, by breaking what it runs.

## Interface

- `soak(config, hours, every_minutes, daemon_unit)`: writes `soak-report.txt` in the state directory, then drains

## Implementation

Kills or freezes a random fuzzer, or restarts the daemon: each once, in random order, before any comes again. It picks only leases with enough time left to notice, since one that ends by itself proves nothing. Never tells the daemon; the event is for the report.

## Assertions

- Breaks only units in the store
- Breaks nothing so late that the daemon could not notice before the report
