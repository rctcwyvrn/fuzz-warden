"""What the terminal says about the agents, of a store that is made up. No model is asked."""

import dataclasses
import time
from pathlib import Path

import pytest

from warden.agent.budget import DAY
from warden.agent.model import ROLES, Model
from warden.config import load
from warden.store.events import record
from warden.store.lock import only_daemon
from warden.store.schema import open_store
from warden.tui import agents as reading
from warden.tui.frame import frame
from warden.tui.page import page
from warden.tui.panels import NAMES, ids, present
from warden.tui.snapshot import read
from warden.tui.text import cells
from warden.tui.view import View, press


@pytest.fixture
def made_up(tmp_path, monkeypatch):
    """The developer works with the fallback, as the primary model is limited."""
    config = load(Path(__file__).parent.parent / "example.toml")
    models = {"big": Model("claude-code", "claude", "opus"), "small": Model("claude-code", "claude", "haiku", usd_a_day=5)}
    roles = dict.fromkeys(ROLES, ("big",)) | {"developer": ("big", "small"), "reviewer": ("small",)}
    config = dataclasses.replace(config, state=tmp_path, agent=dataclasses.replace(config.agent, models=models, roles=roles))
    conn, now = open_store(tmp_path), time.time()
    conn.executemany("insert into jobs values (?, ?, 'toy', ?, 'g', 'e', ?, ?)", [
        (1, "harness", "current", now, "running"), (2, "harness", "next", now, "waiting"), (3, "triage", "crash", now, "waiting")])
    conn.execute("insert into attempts (id, job_id, started_at) values (1, 1, ?)", (now - 600,))
    conn.executemany("insert into sessions values (?, ?, ?, ?, ?, ?, ?, ?)", [
        (1, None, "planner", now - 900, now - 700, "answered", "", 1.5), (2, 1, "developer", now - 600, None, None, None, 0)])
    record(conn, "model_ended", session=1, role="planner", by="big", outcome="answered", detail="", cost_usd=1.5)
    record(conn, "model_ended", session=2, role="developer", by="big", outcome="limited", detail="a made-up limit", cost_usd=0.5)
    record(conn, "model_started", session=2, role="developer", by="small")
    monkeypatch.setattr(reading, "loop", lambda _: "agent")
    return config, conn


def picture(s, view=View(), width=140, height=40, text=None):
    return ["".join(text for text, _ in line) for line in frame(s, view, time.time(), "", width, height, text)]


def states(conn, config):
    return {r.name: r.state for r in read(conn, config).agents.roles}


def test_states(made_up):
    config, conn = made_up
    a = read(conn, config).agents
    roles, models = {r.name: r for r in a.roles}, {m.name: m for m in a.models}
    assert {name: r.state for name, r in roles.items()} == {
        "developer": "runs", "reviewer": "idle"} | dict.fromkeys(("planner", "explorer", "triage", "reporter"), "rests")
    assert roles["developer"].active == "small" and roles["planner"].last == "answered"
    assert {name: r.waiting for name, r in roles.items()} == {
        "planner": None, "developer": 1, "explorer": 0, "triage": 1, "reporter": 0, "reviewer": None}
    assert models["big"].why == "limited" and models["big"].usd == 2 and models["big"].most is None
    assert (models["big"].answered, models["big"].failed, models["big"].limited) == (1, 0, 1)
    assert models["small"].works == ("developer",) and models["small"].until is None
    assert a.plans == (1, config.agent.planner_sessions) and a.work == (1, config.agent.worker_sessions)


def test_money_sessions_and_pauses(made_up):
    config, conn = made_up
    conn.execute("delete from events")
    assert states(conn, config)["planner"] == "paused"  # nothing has happened since the last plan
    full = dataclasses.replace(config, agent=dataclasses.replace(config.agent, planner_sessions=1, worker_sessions=1))
    assert states(conn, full) == {"planner": "full", "developer": "runs", "reviewer": "idle"} | dict.fromkeys(
        ("explorer", "triage", "reporter"), "full")
    record(conn, "model_ended", session=2, role="developer", by="small", outcome="failed", detail="", cost_usd=6)
    a = read(conn, config).agents
    small = next(m for m in a.models if m.name == "small")
    assert small.why == "spent" and small.until == pytest.approx(time.time() + DAY, abs=60)
    assert states(conn, config)["reviewer"] == "rests"


def test_between_sessions(made_up):
    """While the gate measures, no session is open."""
    config, conn = made_up
    conn.execute("update sessions set ended_at = ?, outcome = 'answered' where id = 2", (time.time(),))
    assert states(conn, config)["developer"] == "busy"


def test_a_loop_that_died(made_up, monkeypatch):
    config, conn = made_up
    monkeypatch.setattr(reading, "loop", lambda _: None)
    s = read(conn, config)
    developer = next(r for r in s.agents.roles if r.name == "developer")
    assert developer.state == "LOST" and developer.active is None and not any(m.works for m in s.agents.models)
    text = "\n".join(picture(s))
    assert "NO LOOP" in text and "left open: developer" in text


def test_loop(tmp_path):
    config = dataclasses.replace(load(Path(__file__).parent.parent / "example.toml"), state=tmp_path)
    assert reading.loop(config) is None
    with only_daemon(tmp_path, reading.LOCK):
        assert reading.loop(config).startswith("process ")


def test_panels(made_up):
    s = read(made_up[1], made_up[0])
    text = "\n".join(picture(s, width=160))
    for part in ("agent up", "plans 1/12", "work 1/16", "runs 10m", "1 wait", "big > small", "ok 12m ago", "never ran",
                 "limited 30m", "$2.00", "$0.00/5", "1✓", "1!", "opus"):
        assert part in text
    assert "never ran" not in next(line for line in text.splitlines() if "│ developer" in line).split("││")[0]


@pytest.mark.parametrize("width,height,all_shown", [(100, 36, True), (140, 50, True), (100, 35, False), (80, 24, False), (20, 6, False)])
def test_fills_the_screen(made_up, width, height, all_shown):
    s = read(made_up[1], made_up[0])
    for name in NAMES:
        lines = picture(s, View(name), width, height)
        assert [sum(map(cells, line)) for line in lines] == [width] * height
        text = "\n".join(lines)
        assert all(f" {number} {panel} " in text for number, panel in enumerate(NAMES, 1)) == all_shown
        if all_shown:
            assert all(f"│ {role}" in text for role in ROLES)


def test_pages(made_up):
    config, conn = made_up
    s = read(conn, config)
    assert ids(s, "agents") == list(ROLES) and ids(s, "models") == ["big", "small"]
    found = {item: page(conn, config, name, item) for name in ("agents", "models") for item in ids(s, name)}
    assert "session 1: answered, 3m, $1.50" in found["planner"] and "job 1: has not ended" in found["developer"]
    assert "never run" in found["triage"] and "a made-up limit" in found["big"] and "$5 in 24 hours" in found["small"]


def test_without_agents(made_up):
    """Their panels are left out, and no key leads there."""
    config, conn = made_up
    s = read(conn, dataclasses.replace(config, agent=None))
    assert s.agents is None and "agents" not in present(s) and " 2 agents" not in "\n".join(picture(s))
    names = present(s)
    assert press(View(), "tab", [], 4, names).focus == "targets" == press(View("crashes"), "backtab", [], 4, names).focus
    assert press(View(), "2", [], 4, names) == View() and press(View(), "4", [], 4, names).focus == "targets"
