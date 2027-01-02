"""What planted bugs say about a change."""

from collections.abc import Callable
from dataclasses import dataclass

from warden.planted.bug import Bug
from warden.planted.hunt import Outcome

Hunt = Callable[[list[Bug]], dict[str, Outcome]]


@dataclass(frozen=True)
class Judgement:
    problems: list[str]
    armed: list[str]  # new bugs that are noticed
    better: list[str]  # those of them that the old harness misses


def judge(old: list[Bug], new: list[Bug], *, with_new: Hunt, with_old: Hunt, anywhere: Hunt,
          same: Callable[[str], bool], only_problems: bool = False) -> Judgement:
    """[anywhere] is the old harness too, with all of its targets and checks. [old] and [new] are the bugs of each side. [same] says if a package's harness did not change."""
    def name(bug: Bug) -> str:
        return f"{bug.package}/{bug.name}"

    before = {name(b) for b in old}
    added = [b for b in new if name(b) not in before]
    kept = [b for b in new if name(b) in before and not same(b.package)]
    outcomes = with_new(added + kept)
    # Once more, as some take long and chance decides. Then see if the old harness does any better.
    missed = [b for b in added + kept if not outcomes[name(b)].noticed]
    if missed:
        outcomes |= with_new(missed)
        missed = [b for b in missed if not outcomes[name(b)].noticed]
    known = [b for b in missed if name(b) in before]
    still = with_old(known) if known else {}
    problems = [f"planted bug {name(b)} is not noticed: {outcomes[name(b)].detail}" for b in missed if name(b) not in before]
    problems += [f"planted bug {name(b)} is no longer noticed: {outcomes[name(b)].detail}"
                 for b in known if still[name(b)].noticed]
    if not only_problems:  # A merge is not reverted for what nobody could find out.
        problems += [f"planted bug {name(b)} is not noticed, and the old harness could not be tried: {still[name(b)].detail}"
                     for b in known if still[name(b)].cut_short]
    armed = [b for b in added if outcomes[name(b)].noticed]
    compared = [] if only_problems else [b for b in armed if not same(b.package)]
    already = anywhere(compared) if compared else {}
    better = [name(b) for b in compared if not (already[name(b)].noticed or already[name(b)].cut_short)]
    return Judgement(problems, [name(b) for b in armed], better)
