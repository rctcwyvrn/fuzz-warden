"""The page on which a person talks to the planner."""

from dataclasses import replace

from warden.tui.sheet import length, sheet
from warden.tui.text import Line, fit
from warden.tui.view import View
from warden.tui.wrap import wrap

LONGEST = 4000  # characters of a message
ROWS = 5  # of the screen, for what is being written
KEYS = " enter send  ↑/↓ pgup/pgdn scroll  ctrl-u clear  esc back"


def entry(view: View, width: int, height: int) -> list[Line]:
    """What is being written. Its end, if it is long."""
    rows = wrap(f"> {view.typed}▏", max(1, width - 2))
    return [fit(((" ", ""), (row, "title")), width) for row in rows[-max(1, min(ROWS, height - 3)):]]


def _hidden(text: str | None, width: int, height: int) -> int:
    """How many lines of the conversation do not fit."""
    return max(0, length(text or "", width) - max(0, height - 2))


def chat(view: View, text: str | None, width: int, height: int) -> list[Line]:
    """[height] lines. The latest is at the bottom, and [view.top] says how far back it is scrolled."""
    below = entry(view, width, height)
    room = height - len(below)
    hidden = _hidden(text, width, room)
    return [*sheet(replace(view, top=max(0, hidden - view.top)), text, width, room), *below]


def write(view: View, key: str, text: str | None, width: int, height: int) -> View:
    """While the page is open, for each key but enter. [height] is that of the page."""
    room = height - len(entry(view, width, height))
    hidden, page = _hidden(text, width, room), max(1, room - 3)
    back = {"up": 1, "down": -1, "pgup": page, "pgdn": -page, "home": hidden, "end": -hidden}
    if key == "esc":
        return replace(view, page=None, top=0)
    if key in back:
        return replace(view, top=max(0, min(hidden, view.top + back[key])))
    if key == "backspace":
        return replace(view, typed=view.typed[:-1])
    if key == "clear":
        return replace(view, typed="")
    if len(key) == 1 and key.isprintable():
        return replace(view, typed=(view.typed + key)[:LONGEST])
    return view
