"""Whether a report shows what it says. Everything that a model wrote runs in nix's sandbox only."""

from dataclasses import dataclass
from pathlib import Path

from warden.build.nix import nix

LINES = 60
KILLED = 124


@dataclass(frozen=True)
class Ran:
    statuses: tuple[int, ...]
    output: str

    def __str__(self) -> str:
        said = ", ".join("hung" if s == KILLED else str(s) for s in self.statuses)
        return f"exit status {said}\n{self.output}"


@dataclass(frozen=True)
class Verdict:
    shown: bool  # the program fails every time with the library as it is
    before: Ran
    after: Ran | None = None  # with the fix, if there is one
    tests: str = ""
    wrong: str = ""  # why the fix does not hold

    @property
    def fixed(self) -> bool:
        return self.after is not None and not self.wrong

    def __str__(self) -> str:
        lines = ["The library as it is: " + ("the program fails, so the bug is shown." if self.shown else
                                             "the program does NOT fail every time, so nothing is shown."), str(self.before)]
        if self.after is None:
            return "\n".join([*lines, "No fix: the library's source is unchanged."])
        return "\n".join([*lines, f"With the fix: {self.after}", f"The library's own tests: {self.tests}",
                          f"The fix does NOT hold: {self.wrong}" if self.wrong else "The fix holds."])


def sandboxed() -> bool:
    return nix("config", "show", "sandbox").stdout.strip() == "true"


def built(directory: Path, name: str) -> Path:
    if not sandboxed():
        raise RuntimeError("nix has no sandbox here, and would run what a model wrote with our rights")
    done = nix("build", f"path:{directory}#{name}", "--no-link", "--print-out-paths", "--no-update-lock-file",
               "--max-jobs", "1", "--cores", "4", "--log-lines", LINES)
    if done.returncode:
        raise ValueError(f"{name} does not build:\n" + "\n".join(done.stderr.splitlines()[-LINES - 20:]))
    return Path(done.stdout.strip())


def ran(directory: Path, name: str) -> Ran:
    out = built(directory, name)
    return Ran(tuple(map(int, (out / "statuses").read_text().split())), (out / "output-1").read_text(errors="replace"))


def compare_tests(before: Ran, after: Ran) -> tuple[str, str]:
    """What to say of them, and what it has against the fix. Only ways to run them that work without the fix count."""
    counts = [now for then, now in zip(before.statuses, after.statuses, strict=True) if then == 0]
    if not counts:
        return "they fail or do not build here without the fix too, so they say nothing", ""
    if any(counts):
        return "they pass without the fix, and fail with it", f"the library's own tests fail with it:\n{after.output[-4000:]}"
    return "they pass, with the fix and without", ""


def check(directory: Path, tested: bool) -> Verdict:
    """[tested] says if the library has tests of its own. The fix is fix.patch in the directory, if it has one."""
    before = ran(directory, "run")
    shown = all(before.statuses)
    if not (directory / "fix.patch").exists():
        return Verdict(shown, before)
    after = ran(directory, "run-fixed")
    if any(after.statuses):
        return Verdict(shown, before, after, "not run", "the program still fails with it")
    if not tested:
        return Verdict(shown, before, after, "it has none")
    tests, wrong = compare_tests(ran(directory, "tests"), ran(directory, "tests-fixed"))
    return Verdict(shown, before, after, tests, wrong)
