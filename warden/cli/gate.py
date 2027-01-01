"""Judges a change by hand, as the agent loop does."""

from warden.agent.apart import apart
from warden.build.build import commit_of
from warden.config import Config
from warden.gate.gate import gate as judge


def gate(config: Config, head: str, base: str, compare_seconds: float, hunt_seconds: float) -> bool:
    with apart(config) as mine:
        verdict = judge(mine, commit_of(mine.source, base), commit_of(mine.source, head),
                        compare_seconds=compare_seconds, hunt_seconds=hunt_seconds,
                        say=lambda line: print(line, flush=True))
        print(verdict)
        return verdict.passes
