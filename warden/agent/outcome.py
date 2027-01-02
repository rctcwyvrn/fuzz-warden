"""What came of a session, from what it printed."""

import json
import re
from dataclasses import dataclass

LIMIT = re.compile(r"(usage|session|weekly|rate|opus|5-hour) limit|limit (reached|will reset)|hit your .*limit|\b429\b|too many requests|quota", re.IGNORECASE)


@dataclass(frozen=True)
class Outcome:
    kind: str  # answered, limited or failed
    answer: dict | None
    detail: str
    cost_usd: float = 0


def outcome(output: str, exit_status: int) -> Outcome:
    result = None
    for line in output.splitlines():
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if isinstance(message, dict) and message.get("type") == "result":
            result = message
    if result is None:
        last = output.strip().splitlines()[-1:] or ["it printed nothing"]
        kind = "limited" if LIMIT.search(last[0]) else "failed"
        return Outcome(kind, None, f"no result, exit status {exit_status}: {last[0][:500]}")
    cost = float(result.get("total_cost_usd") or 0)
    answer, said = result.get("structured_output"), str(result.get("result") or "")
    if not result.get("is_error") and isinstance(answer, dict):
        return Outcome("answered", answer, "", cost)
    detail = f"{result.get('subtype')}: {said[:500]}"
    if result.get("api_error_status") == 429 or (result.get("is_error") and LIMIT.search(said)):
        return Outcome("limited", None, detail, cost)
    return Outcome("failed", None, detail, cost)
