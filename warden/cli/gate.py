"""Judges a change by hand, as the agent loop does."""

from warden.agent.apart import apart
from warden.build.build import commit_of
from warden.config import Config
from warden.gate.gate import gate as judge
from warden.rotation.borrow import borrowed
from warden.store.schema import open_store


def say(line: str) -> None:
    print(line, flush=True)


def gate(config: Config, head: str, base: str, compare_seconds: float, hunt_seconds: float) -> bool:
    with apart(config) as own, borrowed(open_store(own.state), own, say) as mine:
        verdict = judge(mine, commit_of(mine.source, base), commit_of(mine.source, head),
                        compare_seconds=compare_seconds, hunt_seconds=hunt_seconds, say=say)
        print(verdict)
        return verdict.passes
