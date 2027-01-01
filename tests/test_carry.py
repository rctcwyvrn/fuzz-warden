"""What was found survives a change of the harness."""

import time

from test_develop import harnesses  # noqa: F401  A fixture.
from test_merge import change

from warden.build.build import build
from warden.campaign import unit as units
from warden.campaign.carry import saved, smallest
from warden.campaign.short import short
from warden.campaign.stats import read_stats
from warden.rotation.candidates import candidates
from warden.rotation.lease import INPUTS, directory, finish, start, watch
from warden.store.schema import open_store
from warden.target.discover import discover


def test_smallest(tmp_path):
    files = {}
    for name, size, reached in (("big", 9, "abc"), ("one", 1, "a"), ("two", 2, "ab"), ("same", 3, "b"), ("last", 8, "c")):
        (tmp_path / name).write_bytes(b"x" * size)
        files[tmp_path / name] = frozenset(reached)
    assert [p.name for p in smallest(files)] == ["one", "two", "last"]


def test_carry(harnesses, tmp_path):  # noqa: F811

    _, config, base = harnesses
    conn, key = open_store(config.state), "jsonaf/sequence/json_text.ml/parse"
    old = build(conn, config, "jsonaf", base)
    target = next(t for t in discover("jsonaf", old) if t.key == key)
    short(config, "jsonaf", target, old, directory(config, str(old), key), config.cores[0], 12)
    had = len(saved(directory(config, str(old), key)))
    new = build(conn, config, "jsonaf", change(config, base, "harnesses/jsonaf/json_text.ml", "\n(* changed *)\n", tmp_path / "a"))
    home = directory(config, str(new), key)
    kept = len(list((home / INPUTS).iterdir()))
    assert new != old and 20 < kept <= had and len(saved(directory(config, str(old), key))) == had
    assert sorted(p.name for p in home.iterdir()) == [INPUTS]
    best = next(c for c in candidates(conn, config, time.time()) if c.target["key"] == key and c.variant == "plain")
    lease = start(conn, config, best, config.cores[0])
    try:
        until = time.time() + 40
        while time.time() < until and conn.execute("select state from leases").fetchone()[0] == "starting":
            for row in conn.execute("select l.*, t.key, t.fuzzer, t.location, t.sequence, t.map_size, b.store_path, b.package from leases l"
                                    " join targets t on t.id = l.target_id join builds b on b.id = t.build_id").fetchall():
                watch(conn, config, row, units.manager())
            time.sleep(1)
        assert conn.execute("select state from leases").fetchone()[0] == "running"
        assert int(read_stats(home / "out/plain/fuzzer_stats")["corpus_count"]) >= kept
    finally:
        finish(conn, config, lease, "ended", "drained")
