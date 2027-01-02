"""What the panels of the agents say: a line for each role, and one for each model."""

from warden.tui.agents import Agents, Model, Role
from warden.tui.text import Line, apart, since

WIDE = 60  # cells, from which there is room for more
STATES = {"runs": "good", "busy": "good", "LOST": "bad", "rests": "warn", "full": "warn", "paused": "dim", "idle": "dim"}
OUTCOMES = {"answered": ("ok", "good"), "limited": ("limit", "warn"), "failed": ("failed", "bad")}


def role(r: Role, now: float, width: int) -> Line:
    time = "" if r.when is None else since(r.when - now if r.state in ("rests", "full", "paused") else now - r.when)
    names = [part for name in r.models for part in ((" > ", "dim"), (name, "good" if name == r.active else ""))][1:]
    queue = ("", "") if r.waiting is None else (f"{r.waiting} wait  ", "accent" if r.waiting else "dim")
    word, style = OUTCOMES.get(r.last, (r.last or "", "dim"))
    came = ((f" {word}", style), (f" {since(now - r.ended)} ago", "dim")) if r.ended else (
        ("" if r.active else " never ran", "dim"),)
    return apart(((f"{r.name:10}", "accent"), (f"{r.state:>6} {time:4} ", STATES[r.state]), queue, *names),
                 came if width >= WIDE else (), width)


def model(m: Model, now: float, width: int) -> Line:
    state = (f"{m.why} {since(m.until - now)}", "warn") if m.until else ("works", "good") if m.works else ("ready", "dim")
    money = f"${m.usd:.2f}" + (f"/{m.most:g}" if m.most is not None else "")
    near = m.most is not None and m.usd >= 0.8 * m.most
    counts = [(f" {n}{mark}", style if n else "dim") for n, mark, style in (
        (m.answered, "✓", "good"), (m.failed, "✗", "bad"), (m.limited, "!", "warn"))]
    return apart(((f"{m.name} ", "accent"), state, ("  " + m.model if width >= WIDE else "", "dim")),
                 ((money, "warn" if near else ""), *counts), width)


def roles(a: Agents | None, now: float, width: int) -> list[Line]:
    return [role(r, now, width) for r in a.roles] if a else []


def models(a: Agents | None, now: float, width: int) -> list[Line]:
    return [model(m, now, width) for m in a.models] if a else []


def note(a: Agents | None, panel: str) -> Line:
    """For the title: whether the loop runs, and how many sessions of the day are used."""
    if a is None or panel not in ("agents", "models"):
        return ()
    if panel == "models":
        return (("in 24 h ", "dim"),)
    return ((f"{a.loop} up  " if a.loop else "NO LOOP  ", "good" if a.loop == "agent" else "warn" if a.loop else "bad"),
            *((f"{name} {n}/{most} ", "warn" if n >= most else "dim") for name, (n, most) in (("plans", a.plans), ("work", a.work))))
