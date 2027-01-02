"""Which files of a build are the harness's own, wherever the package has put them."""

import subprocess
from pathlib import Path

from warden.crashes.reached import SOURCE
from warden.develop.tree import git

PLACES = ("harnesses", "shared")


def own(source: Path, commit: str, store_path: Path) -> frozenset[str]:
    """Those that are in the harness repository, letter for letter. Named as in coverage reports."""
    ours = {line.split()[2] for line in git(source, "ls-tree", "-r", commit, *PLACES).splitlines()}
    built = Path(f"{store_path}{SOURCE}")
    files = [path for path in built.rglob("*") if path.is_file() and not path.is_symlink() and "\n" not in str(path)]
    if not files:
        return frozenset()
    hashes = subprocess.run(["git", "-C", source, "hash-object", "--no-filters", "--stdin-paths"], check=True, capture_output=True,
                            text=True, input="".join(f"{path}\n" for path in files)).stdout.split()
    return frozenset(str(path.relative_to(built)) for path, each in zip(files, hashes, strict=True) if each in ours)
