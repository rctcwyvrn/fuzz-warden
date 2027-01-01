## Function

Settings for the harnesses of Jane Street's public packages.

## Interface

- Like `warden.toml`, with a state directory and a unit prefix of its own

## Implementation

The values of OCAMLRUNPARAM come from dune-fuzz's CLAUDE.md. M and o let the garbage collector do less. Two packages on sockets have exceptions, measured on 2026-12-31 with `--state`; the comments give the reasons. The limit for `async_smtp` was measured on 2027-01-01: eight runs of a minute had 40.7 to 61.6%. One gate takes many such runs, and each has to pass.

`[agent]` holds first guesses: what a session costs in practice is not measured yet. `warden.toml` has none, as its harnesses are not for an agent to change. Clover's nix adds `[agent.fallback]` pointing at its Tinfoil proxy and a dedicated age secret; this file can also carry one for the desktop.

## Assertions

- Shares no core, state directory or unit prefix with another config that runs at the same time
- Names every file in the harness repository's `packages/`
