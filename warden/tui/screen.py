"""`warden tui`: the terminal."""

import contextlib
import curses
import sys
import time
from dataclasses import replace
from pathlib import Path

from warden.config import Config
from warden.tui.ask import Ask
from warden.tui.chat import write
from warden.tui.feed import Feed
from warden.tui.frame import frame, places
from warden.tui.panels import NAMES, ids, present
from warden.tui.sheet import length
from warden.tui.view import CHAT, View, follow, press, turn

COLOURS = {"good": curses.COLOR_GREEN, "warn": curses.COLOR_YELLOW, "bad": curses.COLOR_RED, "accent": curses.COLOR_CYAN}
KEYS = {curses.KEY_DOWN: "down", curses.KEY_UP: "up", curses.KEY_LEFT: "left", curses.KEY_RIGHT: "right",
        curses.KEY_NPAGE: "pgdn", curses.KEY_PPAGE: "pgup", curses.KEY_HOME: "home", curses.KEY_END: "end",
        curses.KEY_BTAB: "backtab", curses.KEY_ENTER: "enter", curses.KEY_BACKSPACE: "backspace"}
CONTROLS = {"\t": "tab", "\n": "enter", "\r": "enter", "\x1b": "esc", "\x7f": "backspace", "\b": "backspace", "\x15": "clear"}


def styles() -> dict[str, int]:
    """Names to attributes. Without colours, only bold, dim and reverse are left."""
    result = {"": curses.A_NORMAL, "dim": curses.A_DIM, "title": curses.A_BOLD, "selected": curses.A_REVERSE}
    coloured = curses.has_colors()
    if coloured:
        curses.use_default_colors()
    for number, (name, colour) in enumerate(COLOURS.items(), 1):
        if coloured:
            curses.init_pair(number, colour, -1)
        result[name] = curses.color_pair(number) if coloured else curses.A_BOLD if name == "bad" else curses.A_NORMAL
    return result


def draw(window: curses.window, lines: list, looks: dict[str, int]) -> None:
    window.erase()
    for y, line in enumerate(lines):
        window.move(y, 0)
        for text, style in line:
            # Writing the last cell of the screen works, but fails to move on from it.
            with contextlib.suppress(curses.error):
                window.addstr(text, looks[style])
    window.refresh()


def pressed(window: curses.window) -> str:
    """The name of a key, or the character. Empty if there is none yet."""
    try:
        code = window.get_wch()
    except curses.error:
        return ""
    if isinstance(code, int):
        return KEYS.get(code, "")
    return CONTROLS.get(code) or (code if code.isprintable() else "")


def talk(view: View, key: str, ask: Ask, feed: Feed, text: str | None, width: int, height: int) -> View:
    if key != "enter":
        return write(view, key, text, width, height)
    if view.typed.strip() and ask.send(view.typed.strip()):
        view = replace(view, typed="", top=0)
    feed.refresh()
    return view


def loop(window: curses.window, config: Config, settings: Path) -> None:
    with contextlib.suppress(curses.error):
        curses.curs_set(0)
    looks, feed, view, ask = styles(), Feed(config), View(), Ask(config, settings)
    window.timeout(250)
    feed.start()
    shown = None
    while True:
        height, width = window.getmaxyx()
        seen, text = feed.latest, feed.text(view.page)
        if shown is not None and seen is not shown:
            view = follow(view, *({name: ids(s, name) for name in NAMES} for s in (shown, seen)))
        shown = seen
        if view.page == CHAT and text is not None and (trouble := ask.trouble()):
            text += f"\n\n# trouble\n\n{trouble}"
        draw(window, frame(seen, view, time.time(), feed.error, width, height, text), looks)
        key = pressed(window)
        if key and view.page == CHAT:
            view = talk(view, key, ask, feed, text, width, height - 2)
        elif key == "r":
            feed.refresh()
        elif key and view.page is not None:
            view = turn(view, key, length(text or "", width), max(1, height - 4))
        elif key:
            lines, room = (ids(seen, view.focus), places(seen, view, width, height)[view.focus].height - 2) if seen else ([], 1)
            view = press(view, key, lines, max(1, room), present(seen) if seen else (view.focus,))
            if view is None:
                return
            if view.page == CHAT:
                ask.resume()


def tui(config: Config, settings: Path) -> None:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise SystemExit("tui needs a terminal; `status` needs none")
    curses.set_escdelay(25)
    with contextlib.suppress(KeyboardInterrupt):
        curses.wrapper(loop, config, settings)
