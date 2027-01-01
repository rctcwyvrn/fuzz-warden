"""Bugs that are put into a library on purpose, each for one check of a harness."""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Bug:
    package: str
    name: str
    target: str  # as in a target's key, without the package
    message: re.Pattern[str]

    @property
    def key(self) -> str:
        return f"{self.package}/{self.target}"


def parse(package: str, name: str, patch: str) -> Bug:
    header = patch.partition("\n--- ")[0]
    fields = {}
    for field in ("Target", "Message"):
        found = re.findall(rf"^{field}: (.+)$", header, re.MULTILINE)
        if len(found) != 1:
            raise ValueError(f"planted/{package}/{name}.patch needs one line \"{field}: ...\" at its top")
        fields[field] = found[0].strip()
    return Bug(package, name, fields["Target"], re.compile(fields["Message"], re.DOTALL))


def bugs(source: Path, commit: str, packages: list[str]) -> list[Bug]:
    """Those of a commit."""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", source, *args], check=True, capture_output=True, text=True).stdout

    found = []
    for path in git("ls-tree", "-r", "--name-only", commit, "planted/").splitlines():
        parts = Path(path).parts
        if len(parts) == 3 and path.endswith(".patch") and parts[1] in packages:
            found.append(parse(parts[1], Path(path).stem, git("show", f"{commit}:{path}")))
    return found
