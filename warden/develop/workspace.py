"""Where an agent works on one job."""

import shutil
from dataclasses import dataclass
from pathlib import Path

from warden.crashes.reached import SOURCE
from warden.develop.tree import export


@dataclass(frozen=True)
class Workspace:
    home: Path

    @property
    def repository(self) -> Path:
        """Its copy of the harness repository. What it changes here counts."""
        return self.home / "repository"

    @property
    def library(self) -> Path:
        """The source of the library under test, as the fuzzer was built from it. To read."""
        return self.home / "library"

    @property
    def campaigns(self) -> Path:
        """What its fuzzers saved. Its file tools do not reach this."""
        return self.home / "campaigns"

    @property
    def saved(self) -> Path:
        """Inputs that failed before, for the tool replay."""
        return self.home / "saved"


def prepare(home: Path, source: Path, commit: str, fuzzer: Path) -> Workspace:
    """Empties [home] first. [fuzzer] is the package, built from the commit."""
    shutil.rmtree(home, ignore_errors=True)
    workspace = Workspace(home)
    export(source, commit, workspace.repository)
    # Without the modes of the nix store, which would make it hard to remove.
    shutil.copytree(f"{fuzzer}{SOURCE}", workspace.library, copy_function=shutil.copyfile,
                    ignore=shutil.ignore_patterns("CLAUDE.md", ".claude"))
    for path in [workspace.library, *workspace.library.rglob("*")]:
        path.chmod(0o755 if path.is_dir() else 0o644)
    workspace.campaigns.mkdir()
    return workspace
