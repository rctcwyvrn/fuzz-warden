"""The harness's own files, wherever a package has put them."""

from test_develop import harnesses  # noqa: F401  A fixture.

from warden.build.attempt import attempt
from warden.crashes.reached import SOURCE
from warden.develop.tree import git
from warden.gate.own import own


def test_own(tmp_path):
    source, built = tmp_path / "source", tmp_path / "built"
    files = {"harnesses/a/stand_in.ml": "let tls = 1\n", "harnesses/a/edited.ml": "let e = 1\n", "shared/io.ml": "let é = 1\r\n",
             "patches/p.ml": "let p = 1\n"}
    for name, text in files.items():
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_bytes(text.encode())
    git(source, "init", "-q")
    git(source, "config", "core.autocrlf", "false")
    git(source, "add", "-A")
    git(source, "commit", "-qm", "x")
    commit = git(source, "rev-parse", "HEAD")
    assert own(source, commit, built) == frozenset()
    there = {"src/tls.ml": files["harnesses/a/stand_in.ml"], "src/with space.ml": files["shared/io.ml"], "src/library.ml": "let l = 1\n",
             "src/edited.ml": "let e = 2\n", "src/patched.ml": files["patches/p.ml"]}
    for name, text in there.items():
        path = built / SOURCE.strip("/") / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
    # What is checked out does not matter.
    (source / "harnesses/a/stand_in.ml").write_text("later")
    assert own(source, commit, built) == {"src/tls.ml", "src/with space.ml"}


def test_the_real_stand_in(harnesses):  # noqa: F811
    _, config, base = harnesses
    built = attempt(config.source, base, "async_smtp", config.state / "root").path
    found = own(config.source, base, built)
    assert {"src/tls_stand_in.ml", "src/tls_format.ml", "session/server.ml"} <= found
    assert {name for name in found if name.startswith("src/")} == {"src/tls_stand_in.ml", "src/tls_format.ml"}
