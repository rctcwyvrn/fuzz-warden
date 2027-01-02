# Every tool that fuzz-warden needs, besides systemd and nix themselves. The nixpkgs revision is
# the one that dune-fuzz pins, so that both share a store; bump them together.
# AFL++ is not here: each package that dune-fuzz builds brings its own.
# No Python packages beyond the test runner: the daemon uses the standard library only.
{ pkgs ? import (builtins.fetchTarball {
    url = "https://github.com/NixOS/nixpkgs/archive/23bf3288d87fd6d46b0f2ef6e7050b770839f5d6.tar.gz";
    sha256 = "sha256-NxW4dvb9hbBje56jymYsBWiG0ychvcbDJknuLDnO7zE=";
  }) {} }:

pkgs.mkShell {
  packages = [
    (pkgs.python3.withPackages (p: [ p.pytest p.pytest-xdist ]))
    pkgs.ruff
    pkgs.git
    pkgs.bubblewrap # for harnesses that an agent wrote
    pkgs.opencode # runs agents on any model but Claude Code's; a new version needs the check in opencode.py.md
  ];
}
