"""Tells a session how much of its time is used. It has no other way to know."""

import os
import time
from collections.abc import Mapping

VARIABLE = "WARDEN_CLOCK"  # for the server of the tools: when the session began, and its minutes


def rule(minutes: float, tools: bool) -> str:
    """For the task."""
    said = f"# Time\n\nAfter {minutes:g} minutes this session is ended, whatever it does, and then there is no answer. Plan for that, and answer in time."
    return said + (" What warden's tools return ends with the time used so far, which includes their own." if tools else "")


def started(minutes: float) -> dict[str, str]:
    return {VARIABLE: f"{time.time()} {minutes:g}"}


def used(environment: Mapping[str, str] = os.environ) -> str:
    """Empty if nobody set a clock."""
    if VARIABLE not in environment:
        return ""
    began, minutes = map(float, environment[VARIABLE].split())
    return f"\n\n[{max(0, int((time.time() - began) / 60))} of {minutes:g} minutes used]"
