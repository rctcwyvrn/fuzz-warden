"""What the reporter can do besides writing files: each public method is one of its tools."""

import shutil
from dataclasses import dataclass
from pathlib import Path

from warden.agent.serve import Tool
from warden.report import layout
from warden.report.check import Verdict, built, check
from warden.report.tests import needs


@dataclass
class Desk:
    repository: Path  # of the harnesses
    base: str
    home: Path

    @property
    def files(self) -> Path:
        """All that the session can read and write."""
        return self.home / "desk"

    @property
    def report(self) -> Path:
        return self.home / "report"

    def _library(self) -> str:
        if not (self.home / "library").exists():
            raise ValueError("call `source` first")
        return (self.home / "library").read_text()

    def _text(self, name: str) -> str:
        path = self.files / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"there is no file {name}")
        return path.read_text()

    def source(self, library: str) -> str:
        layout.start(self.repository, self.base, self.report, library)
        unpacked = built(self.report, "source")
        for place in (self.home / "original", self.files / "source"):
            shutil.rmtree(place, ignore_errors=True)
            # Without the modes of the nix store, which would keep it from being changed.
            shutil.copytree(unpacked, place, copy_function=shutil.copyfile, symlinks=True,
                            ignore=shutil.ignore_patterns("CLAUDE.md", "AGENTS.md", ".claude", ".mcp.json"))
            for path in [place, *place.rglob("*")]:
                if not path.is_symlink():
                    path.chmod(0o755 if path.is_dir() else 0o644)
        (self.home / "library").write_text(library)
        return f"the source of {library}, as its users have it, is in source/"

    def verdict(self, libraries: list[str]) -> Verdict:
        library = self._library()
        tests = needs(self.home / "original")
        layout.program(self.report, self._text("repro.ml"), library, libraries, tests)
        fix, patch = layout.difference(self.home / "original", self.files / "source"), self.report / "fix.patch"
        patch.unlink(missing_ok=True)
        if fix:
            patch.write_text(fix, errors="surrogateescape")
        return check(self.report, tests is not None)

    def check(self, libraries: list[str]) -> str:
        return str(self.verdict(libraries))


def tools(desk: Desk) -> list[Tool]:
    text = {"type": "string"}
    return [
        Tool("source", "Puts the source of a library into source/, unpatched, in place of what is there. Your edits to it are"
             " the fix. The first call can take many minutes.",
             {"library": text | {"description": "the opam package with the bug, such as jsonaf"}}, desk.source),
        Tool("check", "Builds repro.ml and runs it three times with the library as it is, and then with your edits to source/,"
             " if there are any. Runs the library's own tests too.",
             {"libraries": {"type": "array", "items": text, "description":
                            "the dune libraries that repro.ml uses, such as jsonaf or core_unix.filename_unix"}}, desk.check),
    ]
