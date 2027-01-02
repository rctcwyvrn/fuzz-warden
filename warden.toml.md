## Function

Settings for the desktop.

## Interface

- Read by `warden/config.py`; every key is required
- `[variants.*]`: weight in the rotation, and arguments for afl-fuzz
- `[packages.*]`: a package of dune-fuzz's flake, with optional settings: `args`, `environment`, `min_stability`, `without`, a list of variants not to run, and `skip`, a list of targets that get no core, as `FILE/TEST`

## Implementation

`-J` has a small weight: a talk by AFL++'s maintainer reports no bug that it helped to find. h2 has `-t 200` because dune-fuzz's README uses it, to avoid false timeouts.

## Assertions

- The name of a variant is also the name of its fuzzer in AFL++'s output directory
- Exactly the variants with a weight of 1 or more have the guarantee of `max_gap_hours`
