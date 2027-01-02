# fuzz-warden

Runs fuzzers for weeks. It gives cores to the targets that are worth it, checks that each fuzzer really works, and puts
crashes into groups.

If you let them, agents improve the harnesses in the meantime, and look into what the fuzzers find.

Early work, for x86_64 Linux with systemd and nix.

## Fuzzers

It runs any fuzzer, for any language, whose nix packages offer a small [interface](INTERFACE.md): a command that fuzzes
with AFL++, replays an input and measures coverage, and a file that lists the targets. These do:

| Fuzzer | Language | Fuzzes |
|---|---|---|
| [dune-fuzz](https://github.com/rctcwyvrn/dune-fuzz) | OCaml | quickcheck tests of dune projects |
| [haskell-fuzz](https://github.com/rctcwyvrn/haskell-fuzz) | Haskell | QuickCheck tests of cabal packages |

## Fuzzing

No model is involved in this part. Copy `example.toml` to `warden.toml`, which git ignores, and set `source` (a flake whose
packages are fuzzers), `packages`, `state` and `cores` first. `--config FILE` reads another file.

    nix-shell
    python -m warden build      # the packages in warden.toml, from its `source`
    python -m warden verify     # start each target until it is seen to work
    python -m warden daemon     # fuzz until stopped
    python -m warden status     # what runs, measured now
    python -m warden tui        # the same and more, as a dashboard; `c` talks to the planner
    python -m warden crashes    # put what was saved into groups
    python -m warden drain      # end everything; `resume` undoes it

To keep the daemon running after a logout or a reboot, let systemd run it. `start`, `stop`, `restart` and `status` work the
same way, and with `agent` instead of `daemon` they are about the agents:

    python -m warden service install daemon
    python -m warden service start daemon

The state directory can hold bugs that nobody has reported: keep it private.

## Agents

They plan jobs, change harnesses, judge crashes, and write up bugs of the libraries, so far only of those in OCaml. They
run beside the daemon:

    python -m warden --config FILE setup-agents   # choose a primary and a fallback model for each
    python -m warden --config FILE agent          # work until stopped
    python -m warden --config FILE jobs [N]       # what came of their jobs, and what waits
    python -m warden --config FILE findings [N]   # what they think of the crashes
    python -m warden --config FILE job PACKAGE SUBJECT GOAL EVIDENCE    # give them one

- `source` has to be a repository of your own harnesses. The setup writes the `[agent]` part of the settings.
- Each agent can use another model: [Claude Code](https://claude.com/claude-code), with its login or a key, or through
  OpenCode any provider that speaks OpenAI's protocol, also one on your own machine. They use up its limits, or
  money. The settings say how many sessions a day they may start, and what a provider may cost.
- They see the harnesses, the libraries and the crashes, so the companies behind the models do too.
- They have no shell. A change has to pass measurements that no model has a say in, and then a review in a
  session of its own.
- What passes goes to a branch of its own, and is reverted if it does harm. Nothing is pushed, and nobody is contacted.

[CLAUDE.md](CLAUDE.md) has the details of both parts.

## Licence

Copyright (C) 2026 lily (Author). [Fuzz Around and Find Out License](LICENSE), version 2: the Hippocratic License 3.0
with all of its modules, plus sharing of source code, plus the rule to do no evil, where the Author decides what is
evil. It rules out many uses and users, so read it first. It is copyleft, but not open source by the usual definition,
and not compatible with the GPL. Earlier versions of this repository keep the licence they had.
