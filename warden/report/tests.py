"""Finds a library's own tests."""

import re
from pathlib import Path

MARKED = re.compile(r"\((inline_tests|tests?|cram|cram_tests)\b|runtest")
INLINE = re.compile(r"let%(test|test_unit|test_module|expect_test|quick_test)\b")
NEEDS = re.compile(r"\((?:libraries|pps)\b([^()]*)\)")


def tested(directory: Path) -> bool:
    return bool(MARKED.search((directory / "dune").read_text(errors="replace"))) or any(
        INLINE.search(path.read_text(errors="replace")) for path in directory.glob("*.ml") if path.is_file())


def needs(source: Path) -> list[str] | None:
    """The packages that the tests' dune files name, as far as they look like one. None if there are no tests."""
    found = [path for path in source.rglob("dune") if path.is_file() and not path.is_symlink() and tested(path.parent)]
    names = {word.partition(".")[0] for path in found for words in NEEDS.findall(path.read_text(errors="replace")) for word in words.split()}
    return sorted(name for name in names if re.fullmatch(r"[a-z][a-z0-9_-]*", name)) if found else None
