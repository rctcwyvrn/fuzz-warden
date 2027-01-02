"""Decides whether a change may be merged. No model has a say in this."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path

from warden.build.attempt import attempt
from warden.campaign.cores import Cores
from warden.config import Config
from warden.gate import change
from warden.gate.affected import affected, derivations
from warden.gate.bugs import Judgement, judge
from warden.gate.compare import Comparison, compare
from warden.gate.elsewhere import anywhere
from warden.gate.measure import Measurement, ignored, measure
from warden.gate.own import own
from warden.gate.probe import probe
from warden.planted.bug import bugs
from warden.planted.build import build_all
from warden.planted.hunt_all import FAILURES, hunt_all
from warden.target.discover import discover

FEWEST_BRANCHES = 3
RUNS = 2


@dataclass(frozen=True)
class Verdict:
    problems: list[str]
    better: list[str] = field(default_factory=list)  # what the change is good for

    @property
    def passes(self) -> bool:
        return not self.problems and bool(self.better)

    def __str__(self) -> str:
        lines = [f"- {line}" for line in self.problems] or [f"+ {line}" for line in self.better]
        return "\n".join(["passes" if self.passes else "refused", *(lines or ["- it makes nothing better"])])


def compare_package(config: Config, package: str, old: Path | None, new: Path, seconds: float,
                    files: frozenset[str] = frozenset()) -> list[Comparison]:
    """Every target but those that the settings skip, [RUNS] times with each harness. [files] are the harness's own."""
    builds = {"old": {t.key: t for t in discover(package, old)} if old else {},
              "new": {t.key: t for t in discover(package, new)}}
    paths, cores = {"old": old, "new": new}, Cores(config.cores)
    leave_out = ignored(*filter(None, (old, new)), files=files)
    gone = [Comparison([f"{key}: this target is gone"], frozenset(), frozenset())
            for key in builds["old"].keys() - builds["new"].keys()]

    def one(side: str, key: str, number: int) -> Measurement:
        home = config.state / "gate" / side / f"{key.replace('/', '_').replace(' ', '_')}-{number}"
        with cores.one() as cpu:
            return measure(config, package, builds[side][key], paths[side], home, cpu, seconds, leave_out)

    # The daemon never runs these, often because they reach nothing, which would be held against any change.
    measured = [key for key in builds["new"] if key.removeprefix(f"{package}/") not in config.packages[package].skip]
    with ThreadPoolExecutor(cores.count) as pool:
        # Old and new take turns, so that what else the machine does concerns both.
        running = {(key, side, n): pool.submit(one, side, key, n) for key in measured for n in range(RUNS)
                   for side in ("old", "new") if key in builds[side]}
        result, reached = [], set()
        for key in measured:
            try:
                sides = {side: [running[key, side, n].result() for n in range(RUNS) if (key, side, n) in running]
                         for side in ("old", "new")}
            except FAILURES as error:
                result.append(Comparison([str(error)], frozenset(), frozenset()))
            else:
                reached.update(*(m.branches for m in sides["old"]))
                result.append(compare(key, sides["old"], sides["new"]))
    # What another target reached already is nothing new.
    return gone + [replace(c, gained=c.gained - reached) for c in result]


def conclude(comparisons: list[Comparison], judged: Judgement, same: Callable[[str], bool]) -> Verdict:
    gained = {branch for c in comparisons for branch in c.gained}
    problems = [p for c in comparisons for p in c.problems] + judged.problems
    better = [f"notices {name}, which the old harness misses" for name in judged.better]
    better += [f"shows with {name} that a check can fail" for name in judged.armed if same(name.partition("/")[0])]
    if len(gained) >= FEWEST_BRANCHES:
        better.append(f"reaches {len(gained)} more branches of the library, such as {', '.join(sorted(gained)[:5])}")
    return Verdict(problems, better)


def gate(config: Config, base: str, head: str, *, compare_seconds: float = 60, hunt_seconds: float = 300,
         say: Callable[[str], None] = lambda _: None) -> Verdict:
    """[base] and [head] are commits of config.source. Needs to be `apart`."""
    source = config.source
    if wrong := change.problems(change.changed(source, base, head)):
        return Verdict(wrong)
    try:
        before, after = derivations(source, base), derivations(source, head)
        old_bugs, new_bugs = (bugs(source, commit, list(after)) for commit in (base, head))
    except (RuntimeError, ValueError) as error:
        return Verdict([f"it cannot be evaluated: {error}"])
    differ = affected(before, after)
    concerned = differ | ({b.package for b in new_bugs} - {b.package for b in old_bugs}) | {
        b.package for b in new_bugs if (b.package, b.name) not in {(o.package, o.name) for o in old_bugs}}
    if unknown := concerned - config.packages.keys():
        return Verdict([f"{name}: warden's settings do not have this package" for name in sorted(unknown)])
    say(f"affected: {', '.join(sorted(differ)) or 'no harness'}")

    roots = config.state / "gate" / "roots"
    comparisons = []
    for package in sorted(differ):
        new = attempt(source, head, package, roots / f"new-{package}")
        if new.path is None:
            return Verdict([f"{package} does not build:\n{new.log}"])
        old = attempt(source, base, package, roots / f"old-{package}") if package in before else None
        if old and old.path is None:
            return Verdict([f"the old {package} does not build:\n{old.log}"])
        files = own(source, head, new.path) | (own(source, base, old.path) if old else frozenset())
        comparisons += compare_package(config, package, old.path if old else None, new.path, compare_seconds, files)
        say(f"compared {package}")
        # Hunts take longest, and would only confirm it.
        if any(c.problems for c in comparisons):
            return conclude(comparisons, Judgement([], [], []), lambda p: p not in differ)

    took = []  # by the new harness, in seconds

    def told(side: str):
        def tell(bug, outcome):
            say(f"{side} harness, {bug.package}/{bug.name}, {bug.key}: {'noticed' if outcome.noticed else outcome.detail}")
            if side == "new" and outcome.noticed:
                took.append(outcome.seconds)
        return tell

    def hunter(commit: Callable[[], str], side: str):
        return lambda found: hunt_all(config, found, build_all(config, commit(), found, roots / side), hunt_seconds, told(side))

    def old_anywhere(found):
        built = build_all(config, probe(source, base, head), found, roots / "old")
        return anywhere(config, found, built, min(hunt_seconds, max(60, 10 * max(took, default=0))), told("old"))

    judged = judge([b for b in old_bugs if b.package in concerned], [b for b in new_bugs if b.package in concerned],
                   with_new=hunter(lambda: head, "new"), with_old=hunter(lambda: probe(source, base, head), "old"), anywhere=old_anywhere,
                   same=lambda package: package not in differ)
    return conclude(comparisons, judged, lambda package: package not in differ)
