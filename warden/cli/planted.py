"""Shows that the checks of the harnesses can fail, with a planted bug for each."""

from warden.agent.apart import LOCK
from warden.build.build import commit_of
from warden.config import Config
from warden.planted.bug import Bug, bugs
from warden.planted.build import build_all
from warden.planted.hunt import Outcome
from warden.planted.hunt_all import hunt_all
from warden.store.lock import only_daemon


def show(bug: Bug, outcome: Outcome) -> None:
    said = "noticed" if outcome.noticed else "MISSED "
    print(f"{said} {bug.package}/{bug.name} after {outcome.seconds:.0f} s"
          + ("" if outcome.noticed else f": {outcome.detail}"), flush=True)


def planted(config: Config, names: list[str], revision: str, seconds: float) -> bool:
    """Prints a line for each bug, and returns whether all are noticed."""
    with only_daemon(config.state) as alone, only_daemon(config.state, LOCK) as quiet:
        if not (alone and quiet):
            raise SystemExit("a daemon, the agent or a gate uses this state directory")
        commit = commit_of(config.source, revision)
        found = [b for b in bugs(config.source, commit, list(config.packages))
                 if not names or b.package in names or f"{b.package}/{b.name}" in names]
        if unknown := set(names) - {b.package for b in found} - {f"{b.package}/{b.name}" for b in found}:
            raise SystemExit(f"no planted bugs: {', '.join(sorted(unknown))}")
        if not found:
            raise SystemExit("no planted bugs")
        outcomes = hunt_all(config, found, build_all(config, commit, found), seconds, show)
        return all(outcome.noticed for outcome in outcomes.values())
