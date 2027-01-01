## Function

The tools for developing and running fuzz-warden.

## Interface

- Python with pytest and pytest-xdist, ruff, git, bubblewrap

## Implementation

Pins the nixpkgs revision that dune-fuzz pins. nix and systemd come from the system. AFL++ comes with each fuzzer package.

## Assertions

- The revision equals the one in dune-fuzz's `flake.nix`
- No Python library besides the test runner
