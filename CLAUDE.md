# fuzz-warden

Runs dune-fuzz's fuzzers for weeks, in rotation, on a few cores. A daemon without an LLM, in Python's standard
library and SQLite. x86_64 Linux with systemd and nix.

`README.md` is short, for somebody who sees this for the first time. This file has the rest: how it works, and the
rules for changing it. Each code file also has a document beside it, `FILE.md`, which goes deeper. Keep all three in
step with the code.

## Licence

Everything here is under the **Fuzz Around and Find Out License, version 1** (`LICENSE`). It has the terms of GPLv3
with changes in sections 0, 2, 9, 13 and 14. Section 13 is the one that matters: the software is for Good, not Evil,
and the primary contributors decide which is which.

- **It is not the GPL, not MIT, and not open source** by the usual definition. Do not call it any of these, in
  documentation, in metadata, or in a description of the repository. Commits before the licence changed were under MIT.
- **Never copy in code under the GPL, LGPL or AGPL**: these do not allow the extra rule. Code under MIT, BSD or Apache
  2.0 may come in if its notice stays with it. Ask about anything else, and about code without a licence.
- **Running other programs is fine**, whatever their licence: git, nix, systemd and AFL++ are separate programs.
- **Do not edit `LICENSE`** unless asked to. The same text is in github.com/rctcwyvrn/fuzz-around-and-find-out-license
  and in dune-fuzz; a change goes to all three, and a change of meaning is a new version.
- The notice to use: `Copyright (C) 2026 lily. Licensed under the Fuzz Around and Find Out License, version 1.`

## Unreported bugs stay out of the repository

This repository is public, and what it finds is not. Crashes, groups, logs and reports live in the state directory,
which only its user can read. Keep them out of files, tests, commit messages and the history, and make up the
examples in tests and documents. Harnesses that skip known bugs say what the bugs are, so they are private too.

## Commands

    python -m warden [--config FILE] COMMAND

    build [--revision R]                     # every configured package, from a commit
    verify [PACKAGE...] [--variant V]        # start each target until it is seen to work
    planted [PACKAGE | PACKAGE/BUG ...] [--seconds S]   # show that checks notice the bugs planted for them
    gate HEAD [--base B]                     # may this change to the harnesses be merged? Merges nothing
    job PACKAGE SUBJECT GOAL EVIDENCE        # add a job for the agent
    agent [--once]                           # work on the jobs; merges nothing yet
    daemon [--hours H]                       # needs `build` first
    crashes [--minutes M] [--cpu N]          # examine what was saved since the last time
    status                                   # asks systemd and /proc, not only the store
    drain, resume                            # end all leases; start again
    soak [--hours H] [--every-minutes M]     # break fuzzers on purpose, and report whether the daemon noticed

    python -m pytest -q -n 4 --dist worksteal tests     # real fuzzers; one or two minutes
    ruff check --line-length 110 warden

All inside `nix-shell`. `verify`, `planted`, `gate` and the daemon need the state directory for themselves and refuse to share it.

The tests build dune-fuzz's `jsonaf` from `~/code/dune-fuzz`, or from where `DUNE_FUZZ` says. They need a systemd user
session, and use state directories and unit names of their own, so a daemon can go on meanwhile.

## Settings

`warden.toml` is for dune-fuzz's own packages. `janestreet.toml` is for a repository of harnesses that is not public.
Two configurations can run at once if they share no core, state directory or unit prefix.

- `source`: a git repository with a flake, whose packages are fuzzers that dune-fuzz built
- `state`: everything that is found or must survive a restart
- `[variants.*]`: ways to run afl-fuzz, each with a weight in the rotation
- `[packages.*]`: which packages to fuzz, with exceptions for harnesses whose runs differ for a known reason

Every key is required and unknown ones are errors, so that a typo cannot become a default.

## How it works

1. `build/` builds a package from a commit, never from the working tree, and registers its targets (`target/`).
   A target is known by its file and the name of its test, as line numbers change.
2. `rotation/` picks the target and variant for a free core, by recent finds per CPU-hour and by waiting time, and
   gives it a lease of about two hours. No main variant waits longer than `max_gap_hours`.
3. `campaign/` starts the fuzzer as a systemd user unit on one core. It counts as running only once the launch check
   passes: the right binary, core and size of map, the mutator loaded, runs that are stable, and executions that rise.
   What fails three times in a row is left alone until the next build.
4. `daemon.py` looks at every lease every ten seconds. Fuzzers outlive it, and the next daemon takes them over.
5. `crashes/` replays what was saved, shrinks it, and groups it by error and by the functions of the library it needs.
6. `planted/` fuzzes libraries with a bug put there on purpose, one for each check of a harness. It counts as noticed
   only if a crash replays with the expected message, and passes without the bug.
7. `store/` is the database. Everything that a restart must survive is there. `soak/` tests all this for a day.

Units end when the user logs out, unless lingering is on: `loginctl enable-linger`.

## The agent loop, in progress

An agent will change the harnesses by itself. What exists so far: a list of jobs (`work/`), headless Claude sessions
(`agent/`), the gate (`gate/`, `warden gate HEAD`), and the harness developer with its tools and brief (`develop/`).
`warden agent --once` gives it the next job and judges the result. What passes is read by a second model that can only refuse (`review/`). The agent and
`warden gate` have a lock and cores of their own (`[agent]`), so campaigns go on. Still missing are merging and the planner. `develop/brief.md` tells the agent what the gate asks: change both together.

- **A session has no shell.** It has file tools for one directory, and tools of ours from `agent/serve.py`, each of
  which does one thing. Do not add one that runs a command it is given.
- **The gate decides, not a model.** An agent cannot change the gate, nor the planted bugs that it judges by. A review
  by a second model can refuse a change, and never let one pass.
- **What an agent wrote is never trusted.** Its harnesses run in `campaign/sandbox.py`: no network, no home directory.
  git never runs with its directory as a repository. Its commits are on no branch until they are merged.
- **Every refusal has a reason** that is written for the next attempt, and kept.
- **The login is shared with a person.** Limits per day are counted in the store, so a restart does not reset them.

## Easy to break

- **Stop only what we started**, by the exact name of its unit. Never by the name of a program, never with a pattern.
- **A fuzzer that runs is not a fuzzer that works.** Whatever can go wrong silently belongs in the launch check, with
  a test that breaks it on purpose.
- **Another binary never resumes a campaign.** The directory of a campaign is derived from the store path.
- **Record before starting.** No fuzzer may run that the store does not know.
- **The exit status decides if a replay passes.** One that was killed prints the same as one that passes.
- **Replays have limits** of time and memory. Some inputs allocate many gigabytes.
- **The store has rules of its own**: partial unique indices forbid two leases on a core. Keep such rules there.
- New tables and columns must not break a store that exists: `open_store` only creates what is missing.

## Conventions

- One purpose per file, well under 200 lines. Its document is changed in the same commit, and a stale one is a bug.
  Where code contradicts a documented assertion, find out which is right before changing either.
- No Python packages besides the test runner. Tools come from `shell.nix`, pinned to the nixpkgs of dune-fuzz.
- Pure decisions (`score`, `check`, `judge`) are apart from what touches processes, so that tests can make up the facts.
- Comments are short and say why.
- A daemon may run from a checkout. Changing files there changes the program when it restarts: use another worktree.
