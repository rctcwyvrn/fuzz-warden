"""Judges a change by hand, as the agent loop does."""

from warden.build.build import commit_of
from warden.config import Config
from warden.gate.gate import gate as judge
from warden.store.lock import only_daemon


def gate(config: Config, head: str, base: str, compare_seconds: float, hunt_seconds: float) -> bool:
    with only_daemon(config.state) as alone:
        if not alone:
            raise SystemExit("a daemon uses this state directory")
        verdict = judge(config, commit_of(config.source, base), commit_of(config.source, head),
                        compare_seconds=compare_seconds, hunt_seconds=hunt_seconds,
                        say=lambda line: print(line, flush=True))
        print(verdict)
        return verdict.passes
