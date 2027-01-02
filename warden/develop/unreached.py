"""Which branches of the library no input reached, for an agent to read."""

from collections import defaultdict
from pathlib import Path

from warden.crashes.reached import SOURCE

LONGEST = 250


def by_file(lcov: str, leave_out: set[str], own: frozenset[str] = frozenset()) -> dict[str, tuple[int, int, list[int]]]:
    """The library's own files: branches reached, branches in all, and the lines of the others. [own] are single files of the harness."""
    found: dict[str, list[tuple[int, bool]]] = defaultdict(list)
    file = ""
    for line in lcov.splitlines():
        if line.startswith("SF:"):
            file = line[3:].rpartition(SOURCE)[2]
        elif line.startswith("BRDA:") and file.partition("/")[0] not in leave_out | {"dependencies"} and file not in own:
            number, *_, hits = line[5:].split(",")
            found[file].append((int(number), hits not in ("0", "-")))
    return {name: (sum(hit for _, hit in places), len(places), sorted({n for n, hit in places if not hit}))
            for name, places in found.items()}


def summary(files: dict[str, tuple[int, int, list[int]]]) -> str:
    return "\n".join(f"{hit:5} of {total:5} branches reached  {name}" for name, (hit, total, _) in sorted(files.items()))


def lines(files: dict[str, tuple[int, int, list[int]]], file: str, library: Path) -> str:
    """With their text."""
    if file not in files:
        raise ValueError(f"no such file; there are {', '.join(sorted(files))}")
    missing, text = files[file][2], (library / file).read_text(errors="replace").splitlines()
    shown = [f"{n:5}  {text[n - 1].strip() if n <= len(text) else ''}" for n in missing[:LONGEST]]
    if len(missing) > LONGEST:
        shown.append(f"... and {len(missing) - LONGEST} more")
    return "\n".join(shown) or "every branch was reached"
