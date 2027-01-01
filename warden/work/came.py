"""What came of an attempt at a job, whatever kind it is."""

from dataclasses import dataclass

from warden.agent.outcome import Outcome


@dataclass(frozen=True)
class Came:
    outcome: str  # succeeded, failed or interrupted
    reason: str
    commit: str | None = None


def unanswered(outcome: Outcome) -> Came | None:
    """None if there is an answer. The account's limit is not the job's fault."""
    if outcome.kind == "answered":
        return None
    return Came("interrupted" if outcome.kind == "limited" else "failed", outcome.detail)
