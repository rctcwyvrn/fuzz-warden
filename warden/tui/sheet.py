"""Draws a page over the panels."""

from warden.tui.text import Line, fit
from warden.tui.view import View
from warden.tui.wrap import wrap

EDGES = 4  # cells for the frame and its margin


def length(text: str, width: int) -> int:
    return len(wrap(text, max(1, width - EDGES)))


def sheet(view: View, text: str | None, width: int, height: int) -> list[Line]:
    """[height] lines of [width] cells. None is a text that is not read yet."""
    panel, item = view.page
    inner, room = max(1, width - EDGES), max(0, height - 2)
    lines = wrap("reading…" if text is None else text, inner)
    top = max(0, min(view.top, len(lines) - room))
    part = f" {panel}: {item}  {min(top + 1, len(lines))}-{min(top + room, len(lines))}/{len(lines)} "
    result: list[Line] = [fit((("╭─", "accent"), (part, "title"), ("─" * max(0, width - len(part) - 3) + "╮", "accent")), width)]
    for i in range(top, top + room):
        line = lines[i] if i < len(lines) else ""
        result.append((("│ ", "accent"), *fit(((line, "title" if line.startswith("# ") else ""),), inner), (" │", "accent")))
    return [*result, (("╰" + "─" * max(0, width - 2) + "╯", "accent"),)][:height]
