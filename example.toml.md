## Function

Example settings for a repository of harnesses that an agent may change. The tests read them too.

## Interface

- Like `warden.toml`, with an `[agent]`, and a state directory and a unit prefix of its own

## Implementation

Real settings for private harnesses do not belong here: this repository is public, and a limit for one harness would need a commit in it. Clover's are in the infra repository.

`[agent]` holds first guesses: what a session costs in practice is not measured yet. `warden.toml` has none, as its harnesses are not for an agent to change.

## Assertions

- Shares no core, state directory or unit prefix with `warden.toml`
- Names no harness that is not public
