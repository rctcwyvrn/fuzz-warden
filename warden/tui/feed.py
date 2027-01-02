"""Reads snapshots on a thread of its own, so that a slow systemd never holds up the keys."""

import threading

from warden.config import Config
from warden.store.schema import open_store
from warden.tui.page import page
from warden.tui.snapshot import Snapshot, read

INTERVAL = 5  # seconds


class Feed:
    def __init__(self, config: Config):
        self.config = config
        self.latest: Snapshot | None = None
        self.error = ""  # why there is nothing newer
        self._wanted: tuple[str, int | str] | None = None
        self._page: tuple[tuple[str, int | str], str] | None = None
        self._wake = threading.Event()

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def text(self, wanted: tuple[str, int | str] | None) -> str | None:
        """Of the page that is open now, which is kept up to date. None until it is read."""
        if wanted != self._wanted:
            self._wanted = wanted
            self._wake.set()
        have = self._page
        return have[1] if have and have[0] == wanted else None

    def refresh(self) -> None:
        self._wake.set()

    def _run(self) -> None:
        conn = None
        while True:
            self._wake.clear()
            try:
                if conn is None:
                    conn = open_store(self.config.state)
                    conn.execute("pragma query_only = on")
                if wanted := self._wanted:
                    self._page = wanted, page(conn, self.config, *wanted)
                self.latest, self.error = read(conn, self.config), ""
            except Exception as error:  # noqa: BLE001
                # Whatever it is, the screen shows it, and the next round tries again.
                self.error = f"{type(error).__name__}: {error}"
            self._wake.wait(INTERVAL)
