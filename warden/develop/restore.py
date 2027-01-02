"""Takes back what an agent changed. It has no other way to remove a file."""

import shutil
import tempfile
from pathlib import Path

from warden.develop.tree import commit, export
from warden.gate.change import changed


def restore(source: Path, base: str, directory: Path, file: str) -> list[str]:
    """[file], or everything if it is empty, becomes what it is in [base]. Returns the paths."""
    found = changed(source, base, commit(source, base, directory, "Before something is restored"))
    # Only names that git gave are used as paths.
    chosen = [c for c in found if file in ("", c.path)]
    if not chosen:
        names = ", ".join(c.path for c in found) or "none"
        raise ValueError(f"{file} was not changed; these files were: {names}" if file else "nothing was changed")
    with tempfile.TemporaryDirectory() as work:
        original = Path(work) / "original"
        export(source, base, original)
        for change in chosen:
            path = directory / change.path
            path.unlink(missing_ok=True)
            if change.status != "A":
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original / change.path, path)
    return [c.path for c in chosen]
