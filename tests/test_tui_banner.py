"""The banner with the status of the campaign, above panels of a store that is made up."""

import dataclasses
import time

import pytest
from test_tui_agents import made_up, picture  # noqa: F401  A fixture.

from warden.config import Summary
from warden.tui.page import page
from warden.tui.panels import NAMES
from warden.tui.snapshot import read
from warden.tui.text import cells
from warden.tui.view import View, press

LINES = [f"- line {n} of the text" for n in range(1, 9)]


@pytest.fixture
def told(made_up):  # noqa: F811
    config, conn = made_up
    config = dataclasses.replace(config, agent=dataclasses.replace(config.agent, summary=Summary("small", 60, 80, 10, 0.05)))
    return config, conn


def write(conn, count, ago=300, health="bad"):
    conn.execute("insert into summaries (at, health, headline, text) values (?, ?, 'The agents have no tools', ?)",
                 (time.time() - ago, health, "\n".join(LINES[:count])))


@pytest.mark.parametrize("width,height", [(100, 36), (100, 37), (140, 43), (200, 60), (99, 60), (80, 24), (40, 12), (40, 10), (20, 6)])
@pytest.mark.parametrize("count", [0, 3, 8])
def test_fills_the_screen(told, width, height, count):
    config, conn = told
    if count:
        write(conn, count)
    s = read(conn, config)
    for name in NAMES:
        for view in (View(name), View(name, zoomed=True)):
            lines = picture(s, view, width, height)
            assert [sum(map(cells, line)) for line in lines] == [width] * height
    # It takes no panel away.
    shown = "\n".join(picture(s, View(), width, height))
    assert all(f" {number} {panel} " in shown for number, panel in enumerate(NAMES, 1)) == (width >= 100 and height >= 36)


def test_as_much_as_fits(told):
    config, conn = told
    write(conn, 8)
    s = read(conn, config)
    high, low = picture(s, height=50), picture(s, height=36)
    assert "BAD The agents have no tools" in high[1] and "5m ago" in high[1] and LINES[0] in high[2]
    assert LINES[4] in high[6] and "s shows all" in high[6] and "1 cores" in high[7]
    assert "BAD The agents have no tools" in low[1] and "1 cores" in low[2]


def test_what_it_says_of_itself(told):
    config, conn = told
    assert read(conn, dataclasses.replace(config, agent=dataclasses.replace(config.agent, summary=None))).banner is None
    assert "has written none" in picture(read(conn, config))[1]
    write(conn, 1, ago=3 * 3600, health="good")
    assert "STALE, 3h ago" in picture(read(conn, config))[1]
    conn.execute("insert into sessions (role, started_at) values ('summarizer', ?)", (time.time(),))
    assert "writing" in picture(read(conn, config))[1]
    conn.execute("update sessions set ended_at = 1, outcome = 'failed', detail = 'cost' where role = 'summarizer'")
    assert "the last try failed" in picture(read(conn, config))[1]


def test_page(told):
    config, conn = told
    assert page(conn, config, *press(View(), "s", [], 4).page) == "no status yet"
    write(conn, 8, ago=9000, health="good")
    write(conn, 2)
    text = page(conn, config, "status", "latest first")
    assert text.index("bad: The agents") < text.index("good: The agents") and LINES[7] in text
