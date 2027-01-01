"""Names for targets that survive edits above them."""

import re

TEST = re.compile(r"let%(?:test_unit|expect_test|quick_test|test)\b[\s(]*(\"(?:[^\"\\]|\\.)*\"|\w+)?")


def test_name(source: str, line: int) -> str | None:
    """The name of the test that begins at [line] or is the nearest above it."""
    for text in reversed(source.splitlines()[:line]):
        if found := TEST.search(text):
            name = found.group(1)
            return None if name in (None, "_") else name.strip('"')
    return None


def keys(package: str, targets: list[tuple[str, str | None]]) -> list[str]:
    """One key per (location, test name). Equal ones are numbered in order of their lines."""
    bases = []
    for location, name in targets:
        file = location.rpartition(":")[0]
        bases.append(f"{package}/{file}/{name or 'unnamed'}")

    def position(i):
        line, _, nth = targets[i][0].rpartition(":")[2].partition("#")
        return int(line), int(nth or 1)

    seen, result = {}, [""] * len(targets)
    for i in sorted(range(len(targets)), key=position):
        seen[bases[i]] = n = seen.get(bases[i], 0) + 1
        result[i] = bases[i] if n == 1 else f"{bases[i]}~{n}"
    return result
