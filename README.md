# fuzz-warden

Runs the fuzzers that [dune-fuzz](../dune-fuzz) builds for weeks, and gives cores to what is worth it.
A placeholder name. Private: its state holds bugs that nobody has reported.

This is step 1 of the plan in dune-fuzz's `.claude/plans/fuzz-warden.md`: a daemon without an LLM.

    nix-shell
    python -m warden build                  # the packages in warden.toml, from dune-fuzz's main
    python -m warden verify                 # start each target until it is seen to work
    python -m warden daemon
    python -m warden crashes                # put what they saved into groups, by error and code reached
    python -m warden status                 # measured now
    python -m warden drain                  # end everything; `resume` undoes it
    python -m pytest -n 6 tests             # real fuzzers; about a minute

`--config janestreet.toml` runs the harnesses in `~/code/fuzz-warden-janestreet-public-2027`.

`python -m warden soak` breaks fuzzers on purpose while a daemon runs as `warden-daemon.service`, and
says whether it noticed.

Fuzzers are systemd user units, so they end when the user logs out, unless lingering is on.
