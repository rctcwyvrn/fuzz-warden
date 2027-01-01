"""Builds a package with and without its planted bugs."""

import subprocess
from pathlib import Path

from warden.config import Config
from warden.planted.bug import Bug


def build_all(config: Config, commit: str, found: list[Bug], roots: Path | None = None) -> dict[str, Path | None]:
    """By name: PACKAGE, and PACKAGE/BUG. None if it does not build."""
    names = {b.package: b.package for b in found} | {
        f"{b.package}/{b.name}": f"planted.{b.package}.{b.name}" for b in found}
    flake = f"git+file://{config.source}?rev={commit}"
    roots = roots or config.state / "planted" / "roots"
    roots.mkdir(parents=True, exist_ok=True)
    # Together first, several at once. What fails is reported one by one below.
    subprocess.run(["nix", "build", "--no-link", "--keep-going", "--max-jobs", "3", "--cores", "2",
                    *(f"{flake}#{attribute}" for attribute in names.values())],
                   check=False, capture_output=True)
    built = {}
    for name, attribute in names.items():
        root = roots / name.replace("/", "--")
        done = subprocess.run(["nix", "build", f"{flake}#{attribute}", "--out-link", root],
                              check=False, capture_output=True)
        built[name] = root.resolve() if done.returncode == 0 else None
    return built
