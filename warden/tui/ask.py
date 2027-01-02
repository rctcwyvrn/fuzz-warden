"""Hands a message to the planner."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from warden.chat.talk import say, waiting
from warden.config import Config
from warden.store.schema import open_store

ROOT = Path(__file__).resolve().parents[2]
LOG = "chat.log"


class Ask:
    def __init__(self, config: Config, settings: Path):
        self.config, self.settings = config, settings.absolute()
        self.error = ""  # why the last message went nowhere
        self._running: list[subprocess.Popen] = []

    def send(self, text: str) -> bool:
        """Whether it is in the store. An answer can only come if it is."""
        return self._try(lambda conn: say(conn, text))

    def resume(self) -> None:
        """Answers what was left, for example because the computer was switched off."""
        self._try(lambda _: None)

    def trouble(self) -> str:
        """To show below the conversation, or empty."""
        failed = [p for p in self._running if p.poll()]
        self._running = [p for p in self._running if p.poll() is None] + failed[-1:]
        return self.error or (f"the process that answers has failed: see {self.config.state / LOG}" if failed else "")

    def _try(self, first) -> bool:
        self.error = ""
        if self.config.agent is None:
            self.error = "the settings have no [agent], so there is no planner"
            return False
        try:
            conn = open_store(self.config.state)
            try:
                first(conn)
                left = waiting(conn)
            finally:
                conn.close()
        except sqlite3.Error as error:
            self.error = f"not sent: {error}"
            return False
        if left:
            self._start()
        return True

    def _start(self) -> None:
        """A process of its own session, which goes on when the terminal is closed."""
        path = os.pathsep.join(filter(None, [str(ROOT), os.environ.get("PYTHONPATH")]))
        self._running = []
        try:
            with open(self.config.state / LOG, "a") as log:
                self._running.append(subprocess.Popen(
                    [sys.executable, "-m", "warden", "--config", str(self.settings), "answer"], stdin=subprocess.DEVNULL,
                    stdout=log, stderr=log, start_new_session=True, env=os.environ | {"PYTHONPATH": path}))
        except OSError as error:
            self.error = f"nobody can answer: {error}"
