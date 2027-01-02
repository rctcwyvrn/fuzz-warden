"""The terminal's pictures, of a store that is made up. No fuzzer and no terminal is needed."""

import dataclasses
import json
import subprocess
import time
from pathlib import Path

import pytest

from warden.campaign.observe import Observation
from warden.campaign.unit import Unit
from warden.config import load
from warden.store.events import record
from warden.store.schema import open_store
from warden.tui import cores as reading
from warden.tui.feed import Feed
from warden.tui.frame import frame
from warden.tui.page import page
from warden.tui.panels import NAMES, PANELS, ids, present
from warden.tui.snapshot import read
from warden.tui.spark import spark
from warden.tui.text import cells, fit
from warden.tui.view import View, follow, press, turn
from warden.tui.wrap import wrap

KEY = "toy/parse.ml/round trip"


def seen(active):
    stats = {"execs_done": "9000", "edges_found": "140", "saved_crashes": "2", "saved_hangs": "0", "stability": "99.50%"}
    return Observation(Unit(active, 1, "success", 0, frozenset(), 0.0), stats if active else {}, frozenset(), False, frozenset())


@pytest.fixture
def made_up(tmp_path, monkeypatch):
    config = dataclasses.replace(load(Path(__file__).parent.parent / "example.toml"), agent=None, state=tmp_path,
                                 cores=(2, 3, 4, 5))
    conn, now = open_store(tmp_path), time.time()
    about = tmp_path / "toy/share/fuzz/manifest.json"
    about.parent.mkdir(parents=True)
    about.write_text(json.dumps({"interface": 1, "language": "ocaml", "aflplusplus": "/afl", "abilities": [], "harness": [],
                                 "general": [], "targets": []}))
    conn.execute("insert into builds values (1, 'toy', 'c0ffee', ?, ?)", (str(tmp_path / "toy"), now))
    conn.executemany("insert into targets values (?, 1, ?, 'f', 'parse.ml:1', 0, 100)", [(1, KEY), (2, "toy/parse.ml/broken")])
    conn.execute("insert into leases (id, target_id, variant, cpu, unit, manager, started_at, state, execs, edges, cpu_seconds)"
                 " values (1, 1, 'plain', 2, 'w-1', 'm', ?, 'running', 9000, 140, 7200)", (now - 600,))
    conn.executemany("insert into leases (target_id, variant, cpu, unit, manager, started_at, state, ended_at)"
                     " values (2, 'plain', 3, ?, 'm', ?, 'failed', ?)", [(f"w-{n}", now - 900, now - 800) for n in (2, 3, 4)])
    conn.executemany("insert into samples values (1, ?, ?, ?, 9, 2, 0, 99.5)",
                     [(now - 50 + 10 * n, 1000 * n, 100 + 10 * n) for n in range(5)])
    conn.execute("insert into crash_groups values (1, ?, 'crash', 'Failure(\"made\nup\x1b[31m\")', 'f')", (KEY,))
    conn.execute("insert into crashes values (1, 1, 'd', 'p', ?, 3, 1)", (now - 60,))
    conn.executemany("insert into jobs values (?, 'develop', 'toy', ?, 'g', 'e', ?, ?)",
                     [(1, "old", now, "done"), (2, "next", now, "waiting"), (3, "current", now, "running")])
    conn.executemany("insert into attempts (job_id, started_at, ended_at, outcome) values (?, ?, ?, ?)",
                     [(1, now - 99, now - 90, "succeeded"), (3, now - 120, None, None)])
    conn.execute("insert into findings values (1, 'toy', 1, 'c', 1, 'library', 'A made-up title', 't', ?)", (now,))
    conn.execute("insert into sessions (role, started_at, cost_usd) values ('developer', ?, 1.25)", (now - 60,))
    record(conn, "lease_failed", lease=4, reason="it runs nothing")
    monkeypatch.setattr(reading, "observe", lambda *_: seen(True))
    return config, conn


def picture(snapshot, view=View(), width=140, height=40, error="", now=None, text=None):
    lines = frame(snapshot, view, now or time.time(), error, width, height, text)
    return ["".join(text for text, _ in line) for line in lines]


def test_snapshot(made_up):
    config, conn = made_up
    s = read(conn, config)
    assert [(c.cpu, c.state) for c in s.cores] == [(2, "running"), (3, "idle"), (4, "idle"), (5, "idle")]
    assert s.cores[0].rates == pytest.approx((100, 100, 100, 100)) and s.cores[0].edges == (100, 110, 120, 130, 140)
    assert {t.key: t.quarantined for t in s.targets} == {KEY: (), "toy/parse.ml/broken": ("plain",)}
    assert [j["subject"] for j in s.jobs] == ["current", "next", "old"]
    assert s.usd == 1.25 and not s.draining


def test_a_build_without_a_manifest(made_up):
    config, conn = made_up
    assert "build it again" not in "\n".join(picture(read(conn, config)))
    conn.execute("update builds set store_path = '/nowhere'")
    s = read(conn, config)
    assert all(t.unfit for t in s.targets) and "build it again" in "\n".join(picture(s))


def test_a_unit_that_has_gone(made_up, monkeypatch):
    config, conn = made_up
    monkeypatch.setattr(reading, "observe", lambda *_: seen(False))
    s = read(conn, config)
    assert s.cores[0].state == "DEAD" and " 0/s" in picture(s)[0]

    def ends_meanwhile(*_):
        conn.execute("update leases set state = 'ended' where id = 1")
        return seen(False)
    monkeypatch.setattr(reading, "observe", ends_meanwhile)
    assert read(conn, config).cores[0].state == "idle"


def test_systemd_does_not_answer(made_up, monkeypatch):
    """That says nothing about the unit, so it is not called dead."""
    def fails(*_):
        raise subprocess.CalledProcessError(1, "systemctl")
    monkeypatch.setattr(reading, "observe", fails)
    assert read(made_up[1], made_up[0]).cores[0].state == "unknown"


@pytest.mark.parametrize("width,height", [(100, 28), (101, 29), (140, 40), (250, 70), (80, 24), (40, 10), (20, 6), (5, 2)])
@pytest.mark.parametrize("zoomed", [False, True])
def test_fills_the_screen(made_up, width, height, zoomed):
    s = read(made_up[1], made_up[0])
    for name in present(s):
        lines = picture(s, View(name, zoomed), width, height)
        assert [sum(map(cells, line)) for line in lines] == [width] * height


def test_shows_everything(made_up):
    text = "\n".join(picture(read(made_up[1], made_up[0])))
    for part in (KEY, "quarantined: plain", "1× crash", "A made-up title", "current", "it runs nothing",
                 "1/4 cores", "developer 1m", "$1.25", "140 edges", "2 crashes"):
        assert part in text
    assert "\x1b" not in text


def test_small_or_zoomed_shows_one(made_up):
    s = read(made_up[1], made_up[0])
    for lines in (picture(s, View("jobs"), 80, 24), picture(s, View("jobs", True))):
        assert "current" in "\n".join(lines) and "A made-up title" not in "\n".join(lines)


def test_old_news_is_marked(made_up):
    s = read(made_up[1], made_up[0])
    assert "old" not in picture(s)[0]
    assert "1h old" in picture(s, now=s.at + 3600)[0]
    assert "no systemd" in picture(s, error="no systemd")[0]
    assert "locked" in picture(None, error="locked")[0]


def test_cursor_stays_in_view(made_up):
    config, conn = made_up
    for n in range(200):
        conn.execute("insert into events (at, kind, payload) values (0, ?, ?)", (f"number{n}", json.dumps({})))
    s = read(conn, config)
    for at in (0, 7, 100, 200):
        [row] = [line for line in frame(s, View("events", cursors={"events": at}), 0, "", 140, 40)
                 if any(style == "selected" for _, style in line)]
        assert s.events[at]["kind"] in "".join(text for text, _ in row)


def test_keys():
    def after(*keys, count=10):
        view = View()
        for key in keys:
            view = press(view, key, list(range(count)), 4)
        return view
    assert after("q") is None
    assert after("tab").focus == "agents" and after("backtab").focus == after("8").focus == "events"
    assert after("j", "j", "k").cursor(10) == 1 and after("k").cursor(10) == 0
    assert after("G").cursor(10) == 9 and after("G", "pgup").cursor(10) == 5
    assert after("G").cursor(3) == 2 and after("j", count=0).cursor(0) == 0
    assert after("z").zoomed and not after("z", "esc").zoomed
    assert after("j", "enter").page == ("cores", 1) and after("enter", count=0).page is None
    assert after("9") == after("x") == View()


def test_page_keys():
    view = View(page=("jobs", 1))
    for key, top in (("j", 1), (" ", 11), ("G", 20), ("j", 20), ("k", 19), ("x", 19), ("g", 0), ("k", 0)):
        view = turn(view, key, 30, 10)
        assert view.top == top
    for key in ("esc", "enter", "q"):
        assert turn(view, key, 30, 10).page is None
    assert turn(view, "G", 3, 10).top == 0


def test_cursor_follows_its_thing():
    old, new = ({name: rows for name in NAMES} for rows in ([5, 4, 3], [7, 6, 5, 4]))
    assert follow(View(cursors={"events": 1, "jobs": 0, "crashes": 2}), old, new).cursors == {"events": 3, "jobs": 0, "crashes": 2}


def test_every_page(made_up):
    config, conn = made_up
    (config.state / "reports/1").mkdir(parents=True)
    (config.state / "reports/1/README.md").write_text("# Made up\n\nA made-up report.")
    conn.execute("update leases set reason = 'a made-up reason' where id = 1")
    s, found = read(conn, config), {}
    for name in present(s):
        assert len(ids(s, name)) == len(PANELS[name](s, s.at, 100)) > 0
        for item in ids(s, name):
            found[name, item] = page(conn, config, name, item)
            for width, height in ((140, 40), (80, 24), (20, 6)):
                lines = picture(s, View(name, page=(name, item), top=999), width, height, text=found[name, item])
                assert [sum(map(cells, line)) for line in lines] == [width] * height
                assert "\x1b" not in "".join(lines)
    assert "a made-up reason" in found["cores", 2] and found["cores", 2] == found["targets", KEY]
    assert found["cores", 3].startswith("this core runs no fuzzer")
    assert "1, library: A made-up title" in found["crashes", 1]
    assert "Goal: g" in found["jobs", 3] and "at work" in found["jobs", 3]
    assert "A made-up report." in found["findings", 1]
    assert "reason: it runs nothing" in next(text for (name, _), text in found.items() if name == "events")
    assert "joined" in page(conn, config, "crashes", 99) and "no longer" in page(conn, config, "targets", "gone")
    assert "reading…" in "".join(picture(s, View(page=("jobs", 1))))


@pytest.mark.parametrize("text,width,lines", [
    ("one two three", 7, ["one two", "three"]), ("one\n\ntwo", 9, ["one", "", "two"]), ("abcdefgh", 3, ["abc", "def", "gh"]),
    ("  - one two", 7, ["  - one", "  two"]), ("日本語", 4, ["日本", "語"]), ("日本", 1, ["日", "本"]), ("", 5, [])])
def test_wrap(text, width, lines):
    assert wrap(text, width) == lines


def test_text():
    assert fit((("ab", "x"), ("cd", "y")), 3) == (("ab", "x"), ("…", "y"))
    assert sum(cells(c) for text, _ in fit((("日本語", ""),), 4) for c in text) == 4
    assert spark([0, 1, 2, 3], 4) == "▁▃▆█" and spark([5, 5], 4) == "  ▁▁" and spark([], 2) == "  "
    assert len(spark(list(range(999)), 30)) == 30


def test_feed_changes_nothing_and_recovers(made_up, monkeypatch):
    from warden.tui import feed as feeding
    config, conn = made_up
    monkeypatch.setattr(feeding, "INTERVAL", 0.01)
    answers = [ValueError("broken")]

    def reads(store, settings):
        if answers:
            raise answers.pop()
        with pytest.raises(Exception, match="readonly"):
            store.execute("delete from leases")
        return read(store, settings)
    monkeypatch.setattr(feeding, "read", reads)
    feed = Feed(config)
    feed.start()
    until = time.time() + 5
    while feed.latest is None and time.time() < until:
        time.sleep(0.01)
    assert feed.latest and not feed.error
    monkeypatch.setattr(feeding, "read", read)
    assert feed.text(("jobs", 1)) is None
    while feed.text(("jobs", 1)) is None and time.time() < until:
        time.sleep(0.01)
    assert "Goal: g" in feed.text(("jobs", 1)) and feed.text(("jobs", 2)) is None
