"""Ends every lease cleanly, and keeps the daemon from starting new ones."""

from warden.config import Config
from warden.daemon import tick
from warden.store.lock import only_daemon
from warden.store.schema import open_store


def drain(config: Config) -> str:
    conn = open_store(config.state)
    (config.state / "drain").touch()
    # Only one process may end leases. A daemon sees the file in its next round.
    with only_daemon(config.state) as alone:
        if not alone:
            return "the daemon will end all leases; see status"
        tick(conn, config)
        return "all leases have ended"


def resume(config: Config) -> None:
    (config.state / "drain").unlink(missing_ok=True)
