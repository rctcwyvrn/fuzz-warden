"""Breaks long text into lines."""

from warden.tui.text import cells, clean


def wrap(text: str, width: int) -> list[str]:
    """At spaces where possible. What follows keeps the indentation of its line."""
    lines = []
    for line in text.expandtabs(4).splitlines():
        rest = clean(line).rstrip()
        indent = " " * min(len(rest) - len(rest.lstrip()), width // 2)
        while True:
            used = end = 0
            while end < len(rest) and used + cells(rest[end]) <= width:
                used, end = used + cells(rest[end]), end + 1
            if end == len(rest):
                lines.append(rest)
                break
            space = rest.rfind(" ", len(indent) + 1, end + 1)
            end = space if space > 0 and rest[:space].strip() else max(end, len(indent) + 1)
            lines.append(rest[:end].rstrip())
            if not rest[end:].strip():
                break
            rest = indent + rest[end:].lstrip()
    return lines
