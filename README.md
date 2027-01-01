# fuzz-warden

Runs the fuzzers that dune-fuzz builds for weeks, and gives cores to what is worth it. dune-fuzz runs
the quickcheck tests of OCaml projects under AFL++; it is not public yet, and nothing here works without it.

Early work, for x86_64 Linux with systemd and nix. So far it is a daemon without an LLM. An agent that
improves the harnesses is planned.

The state directory can hold bugs that nobody has reported. It is outside this repository; keep it private.

    nix-shell
    python -m warden build                  # the packages in warden.toml, from its `source`
    python -m warden verify                 # start each target until it is seen to work
    python -m warden daemon
    python -m warden crashes                # put what they saved into groups, by error and code reached
    python -m warden status                 # measured now
    python -m warden drain                  # end everything; `resume` undoes it
    python -m pytest -n 6 tests             # real fuzzers; about a minute

`--config janestreet.toml` runs another repository of harnesses, which is not public.

`python -m warden soak` breaks fuzzers on purpose while a daemon runs as `warden-daemon.service`, and
says whether it noticed.

Fuzzers are systemd user units, so they end when the user logs out, unless lingering is on.

## Licence

Copyright (C) 2026 lily. Licensed under the Fuzz Around and Find Out License, version 1: see `LICENSE`. It is
version 3 of the GPL with one more rule, that the software is for Good, not Evil. So it is copyleft, but not
open source by the usual definition, and not compatible with the GPL.
