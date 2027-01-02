"""`warden service`: the daemon and the agents as units of the user's systemd."""

import getpass
import os
import shutil
import subprocess
import time
from pathlib import Path

from warden.campaign import unit as units
from warden.config import Config
from warden.service.file import LOCKS, name, text
from warden.service.holder import holder, unit_of

DIRECTORY = Path(os.environ.get("XDG_CONFIG_HOME") or "~/.config").expanduser() / "systemd/user"
PATIENCE = 90  # seconds; the first nix-shell may have to fetch tools
ACTIONS = ("install", "start", "status", "restart", "stop")


def linger() -> str:
    """Without it, units end when the user logs out."""
    user = getpass.getuser()
    shown = subprocess.run(["loginctl", "show-user", user, "-p", "Linger"], check=False, capture_output=True, text=True).stdout
    if shown.strip() == "Linger=yes":
        return ""
    done = subprocess.run(["loginctl", "enable-linger", user], check=False, capture_output=True, text=True)
    return "turned on linger, so units go on after a logout" if done.returncode == 0 else (
        f"LINGER IS OFF, so units end when you log out; `loginctl enable-linger` failed: {done.stderr.strip()}")


def install(config: Config, settings: Path, which: str) -> str:
    """Also enables it, so that it starts at boot. Starts nothing now."""
    if which == "agent" and config.agent is None:
        raise SystemExit("the settings have no [agent]: run `warden setup-agents`")
    if which == "summarize" and (config.agent is None or config.agent.summary is None):
        raise SystemExit("the settings have no [agent.summary]")
    nix_shell = shutil.which("nix-shell")
    if nix_shell is None:
        raise SystemExit("there is no nix-shell")
    unit, path = name(config, which), DIRECTORY / name(config, which)
    new = text(which, settings.resolve(), nix_shell)
    changed = not path.is_file() or path.read_text() != new
    if changed:
        DIRECTORY.mkdir(parents=True, exist_ok=True)
        path.write_text(new)
    units.systemctl("daemon-reload")
    units.systemctl("enable", unit)
    said = [f"{unit}: {'installed' if changed else 'is installed already'}, and starts at boot", linger()]
    if changed and units.show(unit).active:
        said.append("it runs as it was before: `restart` uses the new file")
    return "\n".join(filter(None, said))


def _foreign(config: Config, which: str) -> str:
    """Who else does this work, outside of the unit."""
    pid = holder(config.state / LOCKS[which])
    if pid is None or unit_of(pid) == name(config, which):
        return ""
    return f"process {pid} of {unit_of(pid) or 'no unit'} uses {config.state / LOCKS[which]}"


def _log(unit: str) -> str:
    return subprocess.run(["journalctl", "--user", "-u", unit, "-n", "10", "--no-pager", "-o", "cat"],
                          check=False, capture_output=True, text=True).stdout.strip()


def _installed(config: Config, which: str) -> str:
    unit = name(config, which)
    if not (DIRECTORY / unit).is_file():
        raise SystemExit(f"{unit} is not installed: run `warden service install {which}`")
    return unit


def begin(config: Config, which: str, action: str) -> str:
    """Starts or restarts it, and waits until it holds its lock: a unit that is active need not work."""
    unit = _installed(config, which)
    if other := _foreign(config, which):
        raise SystemExit(f"{unit} cannot start: {other}. Stop that first")
    if action == "start" and units.show(unit).active:
        return f"{unit} runs already"
    units.forget_failure(unit)
    units.systemctl(action, unit)
    until = time.time() + PATIENCE
    while time.time() < until:
        now, pid = units.show(unit), holder(config.state / LOCKS[which])
        if pid is not None and pid in now.pids:
            return f"{unit} runs, as process {pid}"
        if not now.active or now.result != "success":
            break
        time.sleep(0.5)
    raise SystemExit(f"{unit} does not work. The end of its log:\n{_log(unit)}")


def stop(config: Config, which: str) -> str:
    unit = _installed(config, which)
    units.systemctl("stop", unit)
    said = f"{unit} is stopped, until the next boot or `start`"
    if which == "daemon":
        said += ". Fuzzers go on; `warden drain` ends them"
    return "\n".join(filter(None, [said, _foreign(config, which)]))


def status(config: Config, which: str) -> tuple[str, bool]:
    """And whether it works."""
    unit, other = name(config, which), _foreign(config, which)
    if not (DIRECTORY / unit).is_file():
        return f"{unit}: not installed" + (f", but {other}" if other else ""), False
    shown = dict(line.split("=", 1) for line in units.query(
        "show", unit, "-p", "ActiveState,SubState,ActiveEnterTimestamp,UnitFileState,WorkingDirectory,NRestarts").splitlines())
    pid = holder(config.state / LOCKS[which])
    works = pid is not None and not other
    said = [f"{unit}: {shown['ActiveState']} ({shown['SubState']}), {shown['UnitFileState']}"
            + (f", process {pid} since {shown['ActiveEnterTimestamp']}" if works else "")
            + (f", restarted {shown['NRestarts']} times" if shown["NRestarts"] != "0" else "")]
    if other:
        said.append(f"  {other}")
    if not Path(shown["WorkingDirectory"]).is_dir():
        said.append(f"  {shown['WorkingDirectory']} IS GONE, so it cannot start again: run `install` from another checkout")
    if not works and shown["ActiveState"] != "inactive":
        said.append(f"  IT DOES NOT WORK. The end of its log:\n{_log(unit)}")
    return "\n".join(said), works


def service(config: Config, settings: Path, action: str, which: list[str]) -> bool:
    """Prints what it did. Whether all went well, and for status whether all that was asked for works."""
    if unknown := set(which) - LOCKS.keys():
        raise SystemExit(f"no such service: {', '.join(sorted(unknown))}; there are {', '.join(LOCKS)}")
    # The agents cost money, so they have to be named.
    chosen, well = which or (list(LOCKS) if action == "status" else ["daemon"]), True
    for one in chosen:
        try:
            match action:
                case "install":
                    said = install(config, settings, one)
                case "stop":
                    said = stop(config, one)
                case "status":
                    said, works = status(config, one)
                    well = well and (works or not which and one != "daemon")
                case _:
                    said = begin(config, one, action)
        except subprocess.CalledProcessError as error:
            raise SystemExit(f"systemctl failed: {(error.stderr or str(error)).strip()}") from None
        print(said, flush=True)
    return well
