"""The page of the dashboard on which a person talks to the planner."""

import fcntl
import os
import pty
import select
import struct
import subprocess
import sys
import termios
import time

import pytest
from test_chat import ROOT, chatty, says  # noqa: F401  A fixture.
from test_tui import made_up, picture  # noqa: F401  A fixture.

from warden.chat import talk
from warden.tui.ask import Ask
from warden.tui.chat import write
from warden.tui.page import page
from warden.tui.snapshot import read
from warden.tui.text import cells
from warden.tui.view import CHAT, View, press

LONG = "\n".join(f"line {n}" for n in range(1, 101))


@pytest.mark.parametrize("width,height", [(140, 40), (80, 24), (40, 10), (20, 6)])
@pytest.mark.parametrize("typed", ["", "short", "日本 and many more words " * 30])
def test_fills_the_screen(made_up, width, height, typed):  # noqa: F811
    s = read(made_up[1], made_up[0])
    for text in (None, "", "one", LONG):
        for top in (0, 5, 999):
            lines = picture(s, View(page=CHAT, typed=typed, top=top), width, height, text=text)
            assert [sum(map(cells, line)) for line in lines] == [width] * height
    shown = "\n".join(picture(s, View(page=CHAT, typed=typed), width, height, text=LONG))
    assert "line 100" in shown and "▏" in shown and "line 1 " not in shown
    assert "line 1 " in "\n".join(picture(s, View(page=CHAT, typed=typed, top=999), width, height, text=LONG))


def test_keys():
    view = press(View("jobs"), "c", [], 4)
    assert view.page == CHAT
    for key in ("q", "r", " ", "ł", "x", "backspace", "left", "tab"):
        view = write(view, key, LONG, 80, 22)
    assert view.typed == "qr ł"
    assert write(view, "up", LONG, 80, 22).top == 1 and write(view, "down", LONG, 80, 22).top == 0
    far = write(view, "home", LONG, 80, 22)
    assert far.top == 100 - 19 and write(far, "pgup", LONG, 80, 22) == far and write(far, "end", LONG, 80, 22).top == 0
    closed = write(far, "esc", LONG, 80, 22)
    assert closed.page is None and closed.typed == "qr ł" and press(closed, "c", [], 4).typed == "qr ł"
    assert write(view, "clear", LONG, 80, 22).typed == ""


def test_without_agents(made_up, tmp_path):  # noqa: F811
    config, conn = made_up
    ask = Ask(config, tmp_path / "w.toml")
    assert not ask.send("hello") and "no [agent]" in ask.trouble()
    assert conn.execute("select count(*) from chat").fetchone()[0] == 0 and "Ask the planner" in page(conn, config, *CHAT)


def test_an_answer_that_cannot_start(chatty, tmp_path):  # noqa: F811
    config, conn, _ = chatty
    ask = Ask(config, tmp_path / "missing.toml")
    assert ask.send("hello") and len(talk.waiting(conn)) == 1
    until = time.time() + 20
    while not ask.trouble() and time.time() < until:
        time.sleep(0.05)
    assert "chat.log" in ask.trouble() and "missing.toml" in (config.state / "chat.log").read_text()


def test_in_a_terminal(chatty):  # noqa: F811
    """The real program, with everything but the model."""
    _, conn, tmp_path = chatty
    says(tmp_path, "Nothing is wrong, qr.")
    ours, theirs = pty.openpty()
    fcntl.ioctl(theirs, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 140, 0, 0))
    tui = subprocess.Popen([sys.executable, "-m", "warden", "--config", "w.toml", "tui"], cwd=tmp_path, stdin=theirs, stdout=theirs, stderr=theirs,
                           start_new_session=True, env={k: v for k, v in os.environ.items() if k not in ("LINES", "COLUMNS")} | {"TERM": "xterm", "LC_ALL": "C.UTF-8", "PYTHONPATH": str(ROOT)})
    os.close(theirs)
    seen = b""

    def until(wanted):
        nonlocal seen
        end = time.time() + 30
        while wanted not in seen.decode(errors="replace"):
            assert time.time() < end and tui.poll() is None, seen.decode(errors="replace")[-3000:]
            if select.select([ours], [], [], 0.2)[0]:
                seen += os.read(ours, 65536)
        seen = b""
    try:
        until("1 cores")
        os.write(ours, b"c")
        until("Ask the planner")
        os.write(ours, "qr, żółw?".encode() + b"\x7f\r")
        until("Nothing is wrong, qr.")
        assert [m["text"] for m in conn.execute("select * from chat order by id")] == ["qr, żółw", "Nothing is wrong, qr."]
        os.write(ours, b"\x1b")
        until("1 cores")
        os.write(ours, b"q")
        assert tui.wait(10) == 0
    finally:
        tui.kill()
        os.close(ours)
