"""Which fuzzers differ between two commits."""

import json
from pathlib import Path

from warden.build.nix import nix


def derivations(repository: Path, commit: str) -> dict[str, str]:
    """By package. Raises RuntimeError with nix's words if the flake is broken."""
    done = nix("eval", "--json", f"git+file://{repository}?rev={commit}#packages.x86_64-linux",
               "--apply", "builtins.mapAttrs (_: package: package.drvPath)")
    if done.returncode:
        raise RuntimeError(done.stderr.strip()[-2000:])
    return json.loads(done.stdout)


def affected(old: dict[str, str], new: dict[str, str]) -> set[str]:
    """Those that are new or built differently."""
    return {name for name, path in new.items() if old.get(name) != path}
