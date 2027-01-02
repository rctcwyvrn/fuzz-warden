"""Bubblewrap arguments and environment for an OpenCode session."""

from pathlib import Path

from warden.agent.opencode import KEY

HOME = "/home/warden"


def environment(base: dict[str, str], key: str) -> dict[str, str]:
    """What OpenCode sees: a private HOME and XDG tree, the key, and no warden secrets."""
    kept = {name: base[name] for name in ("PATH", "USER", "LANG", "SSL_CERT_FILE", "NIX_SSL_CERT_FILE") if name in base}
    return kept | {
        "HOME": HOME,
        "XDG_CONFIG_HOME": f"{HOME}/.config",
        "XDG_DATA_HOME": f"{HOME}/.local/share",
        "XDG_STATE_HOME": f"{HOME}/.local/state",
        "XDG_CACHE_HOME": f"{HOME}/.cache",
        "TMPDIR": "/tmp",
        KEY: key,
        "OPENCODE_DISABLE_AUTOUPDATE": "true",
    }


def arguments(session, scratch: Path, command: list[str]) -> list[str]:
    """Confines OpenCode's file tools to the session's paths; the MCP server stays outside via the relay."""
    cwd = Path(session.directory).resolve()
    home = scratch / "home"
    home.mkdir(exist_ok=True, mode=0o700)
    args = [
        "bwrap", "--die-with-parent", "--unshare-pid", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        "--ro-bind", "/nix/store", "/nix/store",
    ]
    for path in ("/etc/resolv.conf", "/etc/hosts", "/etc/passwd", "/etc/group", "/etc/nsswitch.conf",
                 "/etc/localtime", "/etc/ssl", "/etc/ca-certificates", "/bin", "/usr"):
        if Path(path).exists():
            args += ["--ro-bind", path, path]
    args += ["--ro-bind", str(scratch / "etc" / "opencode"), "/etc/opencode"]
    args += ["--bind", str(home), HOME]
    for path, writable in [(cwd, session.writes), *((Path(p).resolve(), session.writes) for p in session.also)]:
        args += ["--bind" if writable else "--ro-bind", str(path), str(path)]
    return [*args, "--chdir", str(cwd), "--", *command]
