# fuzz-warden

Runs fuzzers for weeks, in rotation, on a few cores: those that dune-fuzz builds, and any other nix package that
offers what `INTERFACE.md` asks for. A daemon without an LLM, in Python's standard
library and SQLite. x86_64 Linux with systemd and nix.

`README.md` is short, for somebody who sees this for the first time. This file has the rest: how it works, and the
rules for changing it. Each code file also has a document beside it, `FILE.md`, which goes deeper. Keep all three in
step with the code.

## Licence

Everything here is under the **Fuzz Around and Find Out License, version 2** (`LICENSE`). It is the
Hippocratic License 3.0 with all of its modules, changed in the title, 1.9 to 1.11 and 8.1, and with two sections of
our own: 9, whoever distributes a build shares its source, and 10, no Evil, where the Author (lily) decides what that is.

- **It is not the GPL, not MIT, and not open source** by the usual definition. Do not call it any of these, in
  documentation, in metadata, or in a description of the repository. The first commits were under MIT, and later ones
  under version 1, which had the terms of GPLv3.
- **Never copy in code under the GPL, LGPL or AGPL**: these do not allow our extra rules. Code under MIT, BSD or Apache
  2.0 may come in if its notice stays with it. Ask about anything else, and about code without a licence.
- **Running other programs is fine**, whatever their licence: git, nix, systemd and AFL++ are separate programs.
- **Do not edit `LICENSE`** unless asked to. The same text is in github.com/rctcwyvrn/fuzz-around-and-find-out-license
  and in dune-fuzz; a change goes to all three, and a change of meaning is a new version.
- The notice to use: `Copyright (C) 2026 lily (Author). Licensed under the Fuzz Around and Find Out License, version 2.`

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
    jobs [NUMBER]                            # what came of them, and what waits
    unshelve [NUMBER ...] [--because TEXT]   # list jobs that failed twice, or let the agents try these again
    budget [--reset [NAME ...]]              # the agents' limits of a day: planner, workers, summaries, dollars
    setup-agents                             # choose a primary and a fallback model for each agent
    agent [--once]                           # work on the jobs, and merge what passes
    summarize [--once]                       # a model writes the status of the campaign, hourly and after each attempt
    service install|start|status|restart|stop [daemon] [agent] [summarize]   # as units of systemd; the daemon by default
    findings [NUMBER]                        # what triage decided
    daemon [--hours H]                       # needs `build` first
    crashes [--minutes M] [--cpu N]          # examine what was saved since the last time
    status                                   # asks systemd and /proc, not only the store
    tui                                      # a dashboard of everything, also agents, models and their costs. `c` talks to the planner
    answer                                   # what the tui starts to answer in that chat
    drain, resume                            # end all leases; start again
    soak [--hours H] [--every-minutes M]     # break fuzzers on purpose, and report whether the daemon noticed

    python -m pytest -q -n 4 --dist worksteal tests     # real fuzzers; one or two minutes
    ruff check --line-length 110 warden

All inside `nix-shell`. `verify`, `planted`, `gate` and the daemon need the state directory for themselves and refuse to share it.

The tests build dune-fuzz's `jsonaf` from `~/code/dune-fuzz-public`, or from where `DUNE_FUZZ` says. They need a systemd user
session. Those of the agents also need a clone of a harness repository, which `HARNESSES` names, and are skipped
without it: look for skipped tests in the summary. All use state directories and unit names of their own, so a daemon
can go on meanwhile.

## Settings

`example.toml` is the only settings file here, and the tests read it. Without `--config`, `warden.toml` in the current
directory is read: a copy of the example, which git ignores. Real settings stay out of this repository: clover's are in the
infra repository, and others can be beside their harnesses.
Two configurations can run at once if they share no core, state directory or unit prefix.

- `source`: a git repository with a flake, whose packages are fuzzers that keep to `INTERFACE.md`
- `state`: everything that is found or must survive a restart
- `[variants.*]`: ways to run afl-fuzz, each with a weight in the rotation
- `[packages.*]`: which packages to fuzz, with exceptions for harnesses whose runs differ for a known reason

Every key is required and unknown ones are errors, so that a typo cannot become a default.

## How it works

1. `build/` builds a package from a commit, never from the working tree, and registers its targets (`target/`).
   The package's manifest names them (`target/manifest.py`), by names that stay when the harness is edited.
2. `rotation/` picks the target and variant for a free core, by recent finds per CPU-hour and by waiting time, and
   gives it a lease of about two hours. No main variant waits longer than `max_gap_hours`.
3. `campaign/` starts the fuzzer as a systemd user unit on one core. It counts as running only once the launch check
   passes: the right binary, core and size of map, the mutator loaded, runs that are stable, and executions that rise.
   What fails three times in a row is left alone until the next build.
4. `daemon.py` looks at every lease every ten seconds. Fuzzers outlive it, and the next daemon takes them over.
5. `crashes/` replays what was saved, shrinks it, and groups it by error and by the functions of the library it needs.
6. `planted/` fuzzes libraries with a bug put there on purpose, one for each check of a harness. It counts as noticed
   only if a crash replays with the expected message, and passes without the bug.
7. `tui/` shows all this in the terminal: a thread reads snapshots, and pure functions draw them. On top is the latest summary.
   `c` opens the chat with the planner (`chat/`): a process of its own, `warden answer`, looks things up, and adds or
   withdraws jobs. Nothing asks before a job is added, and jobs from the chat go before all others. Later plans read the chat.
8. `store/` is the database. Everything that a restart must survive is there. `soak/` tests all this for a day.

Units end when the user logs out, unless lingering is on: `loginctl enable-linger`, which `service install` does.
A service (`service/`) runs from the checkout that installed it: install it again from another one before removing that.

## The agent loop, in progress

`warden agent [--once]` runs beside the daemon, with a lock and cores of its own (`[agent]` in the settings).
The gate measures one thing per core, so it can also borrow cores of the daemon while it runs (`borrow`,
`rotation/borrow.py`): their leases end, and the daemon fills them again afterwards, also if the agent dies. Each step
(`cli/agent.py`) groups new crashes, plans if nothing waits, and does one job (`loop/turn.py`):

| Agent | Directory | Gives |
|---|---|---|
| planner | `plan/` | up to three jobs, from a digest that no model made |
| harness developer | `develop/` | a change, which the gate (`gate/`) measures and a reviewer (`review/`) may refuse |
| reverse engineer | `explore/` | ideas, which the planner can make jobs of |
| triage | `triage/` | a verdict on every group of crashes and every suspect: `warden findings` |
| reporter | `report/` | a write-up of each bug of a library, checked without the harness |


A report (`state/reports/FINDING`) has a program without the harness, a fix if one holds, and a flake to see both. The
model writes the program, the text and changes to the source; the flake is ours, and runs happen in nix's sandbox only.
The harness repository describes the unpatched libraries in `nix/stock.nix`. Nobody is contacted.

- Each has a `brief.md`, its system prompt. The briefs, the gate's rules and the harness repository's CLAUDE.md must
  agree: agents are refused for following one against the other.
- `[agent.models.*]` are the models: Claude Code, or OpenCode with any provider that speaks OpenAI's protocol
  (`agent/model.py`). `[agent.roles]` gives each agent a primary model and perhaps a fallback, which takes over, in a new
  workspace (`Session.reset`), when there is no usable answer. `setup-agents` (`setup/`) asks for them.
- A job that failed once starts with the fallback. A reviewer that did not write the change goes first, and with only one
  model it is a session of its own (`agent/order.py`). Nothing checks triage, so give it the best model.
- An attempt at a change starts from the last one that was refused or not finished, if it still fits (`develop/earlier.py`), and
  is judged as a whole. Sessions are told their time, and how much is used with every reply of a tool (`agent/clock.py`). `restore` is the agents' only way to remove a file. Reasons of attempts start with what decided, as readers cut them.
- A model that hit a limit, or has cost `usd_a_day`, rests, and only agents without another one wait (`agent/allowance.py`).
  A change that passed the gate waits up to 6 hours for its review.
- OpenCode runs in bubblewrap with only the session's directories and a managed config; warden's MCP server stays outside
  and is bridged by a socket (`agent/relay.py`). The answer is parsed from the last text step and checked against the
  session's schema, and costs come from OpenCode's `step_finish`.
- Findings can describe unreported bugs. They stay in the state directory.
- The gate recognises the harness's own files by their content (`gate/own.py`), also where a package moves them into the library.
- What passes goes to the branch `agent` of the harness repository, and is on probation for 24 hours of CPU time
  (`merge/`). Harm means an automatic revert. It goes to main only once the gate has refused a set of bad changes.
- `push_to` in `[agent]` names a private repository that gets the branch `agent` whenever it changes, never with force
  (`merge/push.py`). Without it nothing is pushed. Findings are never pushed.
- `warden summarize` (`summarize/`) is a process of its own, so that it also tells of agents that are stuck. It reads the state
  directory, the harnesses, this source and, by `query`, the store, and changes nothing. `[agent.summary]` has its limits.
- Still missing: concolic execution.

## Easy to break

- **Nothing but `target/manifest.py` and `bin/fuzz` may know a fuzzer's ways.** Names of tests, errors, separators and
  lists of libraries belong to the fuzzer. Exception: the reporter (`report/`) only knows OCaml.
- **Names of targets and lines of errors are keys.** If a fuzzer changes them, what was found before is orphaned.
- **Builds from before the interface do not run.** Build every package again before the daemon gets a new warden.
- **Stop only what we started**, by the exact name of its unit. Never by the name of a program, never with a pattern.
- **A fuzzer that runs is not a fuzzer that works.** Whatever can go wrong silently belongs in the launch check, with
  a test that breaks it on purpose.
- **Another binary never resumes a campaign.** The directory of a campaign is derived from the store path.
- **Record before starting.** No fuzzer may run that the store does not know.
- **A failed call to systemd says nothing about a unit**: a deploy breaks the connection for a moment. Ask with `query`,
  and never count a hunt that was cut short as a bug that was missed.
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
