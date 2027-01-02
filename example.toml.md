## Function

Example settings, to be copied. The tests read them too.

## Interface

- Read by `warden/config.py`; every key is required, except `[agent]` as a whole and what is marked as optional
- `[variants.*]`: weight in the rotation, and arguments for afl-fuzz
- `[packages.*]`: a package of the flake in `source`, with optional settings: `args`, `environment`, `min_stability`, `without`, a list of variants not to run, and `skip`, a list of targets that get no core, as `FILE/TEST`

## Implementation

Real settings for private harnesses do not belong here: this repository is public, and a limit for one harness would need a commit in it. Clover's are in the infra repository.

`[agent.models.*]` and `[agent.roles]` are what `setup-agents` writes. The example has one model, so that it works wherever Claude Code is logged in.

`[agent]` holds first guesses: what a session costs in practice is not measured yet. `-J` has a small weight: a talk by AFL++'s maintainer reports no bug that it helped to find.

`[agent.summary]` is a comment, as it lets a model read everything in `state`, and needs a process of its own.

`borrow` is a comment, as it depends on which cores of a machine are equally fast.

## Assertions

- The name of a variant is also the name of its fuzzer in AFL++'s output directory
- Exactly the variants with a weight of 1 or more have the guarantee of `max_gap_hours`
- Names no harness that is not public
