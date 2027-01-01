# fuzz-warden

Runs the fuzzers that [dune-fuzz](https://github.com/rctcwyvrn/dune-fuzz) builds for weeks. It gives cores to the
targets that are worth it, checks that each fuzzer really works, and puts crashes into groups.

Early work, for x86_64 Linux with systemd and nix. An agent that improves the harnesses is planned.

    nix-shell
    python -m warden build      # the packages in warden.toml, from its `source`
    python -m warden verify     # start each target until it is seen to work
    python -m warden daemon     # fuzz until stopped
    python -m warden status     # what runs, measured now
    python -m warden crashes    # put what was saved into groups
    python -m warden drain      # end everything; `resume` undoes it

Set `source`, `state` and `cores` in `warden.toml` first. The state directory can hold bugs that nobody has reported:
keep it private. [CLAUDE.md](CLAUDE.md) has the details.

## Licence

Copyright (C) 2026 lily. [Fuzz Around and Find Out License](LICENSE), version 1: the terms of GPLv3, plus the rule
that the software is for Good, not Evil. So it is copyleft, but not open source by the usual definition, and not
compatible with the GPL.
