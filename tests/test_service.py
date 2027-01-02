"""Units of systemd, under names of their own and in the runtime directory, which a reboot empties."""

import contextlib
import dataclasses
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from warden.campaign import unit as units
from warden.config import load
from warden.service import service as module
from warden.service.file import name, text
from warden.service.holder import holder, unit_of
from warden.store.lock import only_daemon

EXAMPLE = Path(__file__).parent.parent / "example.toml"


@contextlib.contextmanager
def held(state):
    """By another process."""
    code = ("import sys; from pathlib import Path; from warden.store.lock import only_daemon\n"
            f"with only_daemon(Path({str(state)!r})): print('ready', flush=True); sys.stdin.read()")
    process = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=EXAMPLE.parent)
    try:
        process.stdout.readline()
        yield process
    finally:
        process.communicate()


def test_holder(tmp_path):
    assert holder(tmp_path / "lock") is None
    with held(tmp_path) as process:
        assert holder(tmp_path / "lock") == process.pid and unit_of(process.pid)
    assert holder(tmp_path / "lock") is None
    with only_daemon(tmp_path):
        assert holder(tmp_path / "lock") == os.getpid()


def test_odd_paths(tmp_path):
    odd = tmp_path / "a b%h$HOME'\"c"
    unit = f"wardentest-{uuid.uuid4().hex[:8]}.service"
    (tmp_path / unit).write_text(text("daemon", odd / "w.toml", "/bin/sh", root=odd))
    said = subprocess.run(["systemd-analyze", "--user", "verify", "--man=no", tmp_path / unit], capture_output=True, text=True, check=False)
    assert unit not in said.stderr, said.stderr


@pytest.fixture
def config(tmp_path, monkeypatch):
    """Without builds, so the daemon has nothing to start."""
    state, prefix = tmp_path / "state", f"wardentest{uuid.uuid4().hex[:8]}"
    lines = [f'state = "{state}"' if line.startswith("state =") else f'unit_prefix = "{prefix}"' if line.startswith("unit_prefix") else line
             for line in EXAMPLE.read_text().splitlines()]
    (tmp_path / "w.toml").write_text("\n".join(lines))
    monkeypatch.setattr(module, "DIRECTORY", Path(os.environ["XDG_RUNTIME_DIR"]) / "systemd/user")
    monkeypatch.setattr(module, "linger", lambda: "")
    config = load(tmp_path / "w.toml")
    yield config
    unit = name(config, "daemon")
    for action in ("stop", "disable"):
        subprocess.run(["systemctl", "--user", action, unit], check=False, capture_output=True)
    (module.DIRECTORY / unit).unlink(missing_ok=True)
    units.systemctl("daemon-reload")


def test_life(config, tmp_path, capsys):
    def do(action):
        well = module.service(config, tmp_path / "w.toml", action, [])
        return well, capsys.readouterr().out
    with pytest.raises(SystemExit, match="not installed"):
        do("start")
    assert do("status")[1].count("not installed") == 3
    assert "installed, and starts at boot" in do("install")[1] and "already" in do("install")[1]
    assert holder(config.state / "lock") is None
    assert "runs, as process" in do("start")[1] and "runs already" in do("start")[1]
    first = holder(config.state / "lock")
    well, said = do("status")
    assert well and "active (running), enabled" in said and str(first) in said
    assert "runs, as process" in do("restart")[1] and holder(config.state / "lock") not in (None, first)
    assert "is stopped" in do("stop")[1] and holder(config.state / "lock") is None
    assert not do("status")[0]


def test_somebody_else_runs_it(config, tmp_path):
    module.service(config, tmp_path / "w.toml", "install", ["daemon"])
    with held(config.state) as process:
        for action in ("start", "restart"):
            with pytest.raises(SystemExit, match=f"process {process.pid} of"):
                module.service(config, tmp_path / "w.toml", action, ["daemon"])
        assert process.poll() is None and not units.show(name(config, "daemon")).active
        said, works = module.status(config, "daemon")
        assert str(process.pid) in said and not works


def test_checkout_is_gone(config, tmp_path):
    module.service(config, tmp_path / "w.toml", "install", ["daemon"])
    path = module.DIRECTORY / name(config, "daemon")
    path.write_text(path.read_text().replace(f"WorkingDirectory={EXAMPLE.parent.resolve()}", f"WorkingDirectory={tmp_path}/none"))
    units.systemctl("daemon-reload")
    assert "IS GONE" in module.status(config, "daemon")[0]
    with pytest.raises(SystemExit, match="does not work"):
        module.begin(config, "daemon", "start")


def test_names_are_checked(config, tmp_path):
    with pytest.raises(SystemExit, match="no such service"):
        module.service(config, tmp_path, "stop", ["agents"])
    with pytest.raises(SystemExit, match="setup-agents"):
        module.install(dataclasses.replace(config, agent=None), tmp_path, "agent")
