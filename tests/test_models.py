"""Which model works on what, and when it rests."""

import dataclasses
import math
import time
from pathlib import Path

import pytest

from warden.agent.allowance import left, rests, role_rests
from warden.agent.budget import wait
from warden.agent.claude_run import environment
from warden.agent.model import ROLES, Model, Price, models, roles
from warden.agent.order import order
from warden.config import load
from warden.plan.plan import QUIET_HOURS, RETRY_MINUTES, due
from warden.store.events import record
from warden.store.schema import open_store
from warden.work import jobs

EXAMPLE = Path(__file__).parent.parent / "example.toml"
CONFIG = load(EXAMPLE)
CHEAP = Model("opencode", "opencode", "m", "http://x/v1", None, Price(1, 2, 0.5), 5)


def agent(*names, **more):
    """Every role has these, and the limits are the example's."""
    return dataclasses.replace(CONFIG.agent, models=CONFIG.agent.models | {"cheap": CHEAP},
                               roles=dict.fromkeys(ROLES, names) | more)


def ended(conn, by, outcome="answered", usd=0.0, session=1):
    record(conn, "model_ended", session=session, by=by, outcome=outcome, cost_usd=usd)


def test_primary_then_fallback(tmp_path):
    conn = open_store(tmp_path)
    chosen = agent("cheap", "claude", triage=("claude",))
    jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
    _, attempt = jobs.begin(conn)
    now = time.time()
    assert all(order(conn, chosen, role, attempt, now) == ("cheap", "claude") for role in ROLES if role != "triage")
    assert order(conn, chosen, "triage", attempt, now) == ("claude",)
    jobs.end(conn, attempt, "interrupted", "stopped")
    _, attempt = jobs.begin(conn)
    assert order(conn, chosen, "developer", attempt, now) == ("cheap", "claude")
    jobs.end(conn, attempt, "failed", "refused")
    _, attempt = jobs.begin(conn)
    assert order(conn, chosen, "developer", attempt, now) == ("claude", "cheap")
    assert order(conn, chosen, "planner", None, now) == ("cheap", "claude")


def test_nobody_reviews_their_own_change(tmp_path):
    conn = open_store(tmp_path)
    jobs.add(conn, "harness", "jsonaf", "s", "g", "e")
    _, attempt = jobs.begin(conn)
    number = conn.execute("insert into sessions (attempt_id, role, started_at) values (?, 'developer', 1)", (attempt,)).lastrowid
    ended(conn, "cheap", session=number)
    now = time.time()
    assert order(conn, agent("cheap", "claude"), "reviewer", attempt, now) == ("claude", "cheap")
    assert order(conn, agent("claude", "cheap"), "reviewer", attempt, now) == ("claude", "cheap")
    # With one model, a session of its own has to do.
    assert order(conn, agent("cheap"), "reviewer", attempt, now) == ("cheap",)


def test_money(tmp_path):
    conn, chosen, now = open_store(tmp_path), agent("cheap", "claude"), time.time() + 1
    ended(conn, "cheap", usd=3)
    ended(conn, "claude", usd=50)
    assert left(conn, chosen, "cheap", now) == pytest.approx(2) and left(conn, chosen, "claude", now) == math.inf
    assert not rests(conn, chosen, "cheap", now)
    ended(conn, "cheap", usd=2.5)
    assert order(conn, chosen, "planner", None, now) == ("claude",) and wait(conn, chosen, "planner", now) == 0
    # Until the first of the two is a day old, as 2.5 are less than 5.
    assert wait(conn, agent("cheap"), "worker", now) == pytest.approx(24 * 3600, abs=5)


def test_limit_of_one_model(tmp_path):
    """Only those who need it wait."""
    conn, chosen = open_store(tmp_path), agent("cheap", "claude", triage=("claude",))
    ended(conn, "claude", "limited")
    now = time.time()
    assert role_rests(conn, chosen, "triage", now) > 0 and not role_rests(conn, chosen, "developer", now)
    assert wait(conn, chosen, "worker", now) == 0 and wait(conn, agent("claude"), "worker", now) > 0
    assert not rests(conn, chosen, "claude", now + 3600)
    for kind in ("triage", "harness"):
        jobs.add(conn, kind, "jsonaf", kind, "g", "e")
    assert jobs.begin(conn, ["triage"])[0]["kind"] == "harness" and jobs.begin(conn, ["triage"]) is None
    assert jobs.begin(conn)[0]["kind"] == "triage"


def test_key_for_claude_code(tmp_path):
    (tmp_path / "key").write_text("secret\n")
    model = Model("claude-code", "claude", "opus", "http://x", tmp_path / "key")
    given = environment(model, 1)
    assert given["ANTHROPIC_API_KEY"] == "secret" and given["ANTHROPIC_BASE_URL"] == "http://x"
    assert "ANTHROPIC_API_KEY" not in environment(CONFIG.agent.models["claude"], 1)


@pytest.mark.parametrize("wrong,message", [
    ({"kind": "other"}, "kind"), ({"kind": "opencode"}, "usd_per_million"), ({"base_url": "http://x"}, "login"),
    ({"usd_a_day": 0}, "more than 0")])
def test_models_are_checked(wrong, message):
    with pytest.raises(ValueError, match=message):
        models({"a": {"kind": "claude-code", "program": "claude", "model": "m"} | wrong})


def test_roles_are_checked():
    known, whole = {"a": CHEAP, "b": CHEAP, "c": CHEAP}, {role: ["a"] for role in ROLES}
    assert roles(whole | {"triage": ["b", "a"]}, known)["triage"] == ("b", "a")
    for wrong in ([], ["a", "a"], ["a", "b", "c"], ["d"], "a"):
        with pytest.raises(ValueError):
            roles(whole | {"triage": wrong}, known)
    with pytest.raises(ValueError, match="exactly"):
        roles({"planner": ["a"]}, known)


def test_settings_from_before(tmp_path):
    old = EXAMPLE.read_text().replace('branch = "agent"', 'branch = "agent"\nmodel = "opus"')
    (tmp_path / "w.toml").write_text(old)
    with pytest.raises(ValueError, match="setup-agents"):
        load(tmp_path / "w.toml")


def test_planner_tries_again(tmp_path):
    conn, now = open_store(tmp_path), time.time()
    def planned(ago, outcome):
        conn.execute("insert into sessions (role, started_at, ended_at, outcome) values ('planner', ?, ?, ?)", (now - ago, now - ago, outcome))
    planned(60, "failed")
    assert not due(conn, now) and due(conn, now + 60 * RETRY_MINUTES)
    planned(30, "answered")
    assert not due(conn, now + 60 * RETRY_MINUTES) and due(conn, now + 3600 * QUIET_HOURS)
