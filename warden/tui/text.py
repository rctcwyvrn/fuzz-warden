"""Styled text that fits a number of cells."""

import time
import unicodedata

# Pieces of text, each with the name of a style; see screen.py for what these look like.
Line = tuple[tuple[str, str], ...]


def clean(text: str) -> str:
    """On one line, and without what a terminal would obey: fuzzers and models wrote some of this."""
    return "".join(c if c.isprintable() else " " for c in str(text))


def cells(char: str) -> int:
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in "WF" else 1


def fit(line: Line, width: int) -> Line:
    """Exactly [width] cells: cut with an ellipsis, or filled up with spaces."""
    parts = [(clean(text), style) for text, style in line]
    used = sum(cells(c) for text, _ in parts for c in text)
    if used <= width:
        return (*parts, (" " * (width - used), ""))
    result, left = [], width - 1
    for text, style in parts:
        kept = ""
        for c in text:
            if cells(c) > left:
                return (*result, (kept + "…" + " " * left, style)) if width > 0 else ()
            kept, left = kept + c, left - cells(c)
        result.append((kept, style))
    return tuple(result)


def apart(left: Line, right: Line, width: int) -> Line:
    """[right] at the right edge, and whatever fits of [left] before it."""
    room = width - sum(cells(c) for text, _ in right for c in clean(text))
    return fit(left + right, width) if room < 12 else fit((*fit(left, room - 1), (" ", ""), *right), width)


def short(number: float) -> str:
    for size, unit in ((1e9, "G"), (1e6, "M"), (1e3, "k")):
        if number >= size:
            return f"{number / size:.1f}{unit}"
    return f"{number:.0f}"


def since(seconds: float) -> str:
    for size, unit in ((86400, "d"), (3600, "h"), (60, "m")):
        if seconds >= size:
            return f"{seconds / size:.0f}{unit}"
    return f"{max(seconds, 0):.0f}s"


def clock(at: float) -> str:
    return time.strftime("%m-%d %H:%M:%S", time.localtime(at))
