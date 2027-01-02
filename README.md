# fuzz-warden

Runs the fuzzers that [dune-fuzz](https://github.com/rctcwyvrn/dune-fuzz) builds for weeks. It gives cores to the
targets that are worth it, checks that each fuzzer really works, and puts crashes into groups.

If you let them, agents improve the harnesses in the meantime, and look into what the fuzzers find.

It runs [other fuzzers](INTERFACE.md) too, if their nix packages offer the same.

Early work, for x86_64 Linux with systemd and nix.

## Fuzzing

No model is involved in this part. Set `source`, `state` and `cores` in `warden.toml` first.

    nix-shell
    python -m warden build      # the packages in warden.toml, from its `source`
    python -m warden verify     # start each target until it is seen to work
    python -m warden daemon     # fuzz until stopped
    python -m warden status     # what runs, measured now
    python -m warden tui        # the same and more, as a dashboard that stays up to date
    python -m warden crashes    # put what was saved into groups
    python -m warden drain      # end everything; `resume` undoes it

The state directory can hold bugs that nobody has reported: keep it private.

## Agents

They plan jobs, change harnesses, judge crashes, and write up bugs of the libraries. They run beside the daemon:

    python -m warden --config FILE agent          # work until stopped
    python -m warden --config FILE jobs [N]       # what came of their jobs, and what waits
    python -m warden --config FILE findings [N]   # what they think of the crashes
    python -m warden --config FILE job PACKAGE SUBJECT GOAL EVIDENCE    # give them one

- Start from a copy of `example.toml`, for a repository of your own harnesses. Keep the copy out of this one.
- They need [Claude Code](https://claude.com/claude-code), logged in, and use up its limits. The settings say how many
  sessions a day they may start. Another model can do most of the work through OpenCode, and leave Claude the
  reviews and the crashes.
- They see the harnesses, the libraries and the crashes, so the company behind the model does too.
- They have no shell. A change has to pass measurements that no model has a say in, and then a review in a
  session of its own.
- What passes goes to a branch of its own, and is reverted if it does harm. Nothing is pushed, and nobody is contacted.

[CLAUDE.md](CLAUDE.md) has the details of both parts.

## Licence

Copyright (C) 2026 lily (Author). [Fuzz Around and Find Out License](LICENSE), version 2: the Hippocratic License 3.0
with all of its modules, plus sharing of source code, plus the rule to do no evil, where the Author decides what is
evil. It rules out many uses and users, so read it first. It is copyleft, but not open source by the usual definition,
and not compatible with the GPL. Earlier versions of this repository keep the licence they had.
