"""Watches one OpenCode process: its stream, its cost and its answer."""

import json
import os
import selectors
import signal
import subprocess
import time
from pathlib import Path

from warden.agent import schema as answers
from warden.agent.outcome import LIMIT, Outcome
from warden.agent.process import die_with_parent


class Events:
    def __init__(self) -> None:
        self.text, self.cost, self.last, self.error = "", 0.0, "", None

    def line(self, raw: bytes) -> None:
        said = raw.decode("utf-8", "replace").strip()
        if not said:
            return
        self.last = said
        try:
            message = json.loads(said)
        except ValueError:
            return
        if not isinstance(message, dict):
            return
        part = message.get("part") if isinstance(message.get("part"), dict) else {}
        match message.get("type"):
            case "step_start":
                self.text = ""
            case "text":
                self.text += str(part.get("text") or "")
            case "step_finish":
                self.cost += float(part.get("cost") or 0)
            case "error":
                self.error = str(message.get("error") or message)[:500]

    def limited(self) -> bool:
        """By the provider. Only errors count, as a model can write about limits."""
        return self.error is not None and LIMIT.search(self.error) is not None


def stop(process: subprocess.Popen | None) -> None:
    if process is None:
        return
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass


def watch(session, command: list[str], env: dict[str, str], log: Path, minutes: float,
          limit: float) -> Outcome:
    """Feeds the task, reads JSON events, enforces time and cost, and turns the last answer into an Outcome."""
    events = Events()
    task, sent, buffer = session.task.encode(), 0, b""
    error = over = None
    with log.open("ab") as out:
        process = subprocess.Popen(
            command, cwd=session.directory, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=die_with_parent)  # noqa: PLW1509
        selector = selectors.DefaultSelector()
        try:
            os.set_blocking(process.stdin.fileno(), False)
            os.set_blocking(process.stdout.fileno(), False)
            if task:
                selector.register(process.stdin, selectors.EVENT_WRITE, "task")
            else:
                process.stdin.close()
            selector.register(process.stdout, selectors.EVENT_READ, "output")
            deadline, done = time.monotonic() + minutes * 60, False
            while not done and error is None and over is None:
                left = deadline - time.monotonic()
                if left <= 0:
                    error = f"not done after {minutes:g} minutes"
                    break
                for key, _ in selector.select(timeout=left):
                    if key.data == "task":
                        try:
                            sent += os.write(key.fd, task[sent:sent + 65536])
                        except BlockingIOError:
                            continue
                        except BrokenPipeError:
                            selector.unregister(key.fileobj)
                            process.stdin.close()
                            continue
                        if sent >= len(task):
                            selector.unregister(key.fileobj)
                            process.stdin.close()
                        continue
                    try:
                        chunk = os.read(key.fd, 65536)
                    except BlockingIOError:
                        continue
                    if not chunk:
                        done = True
                        break
                    out.write(chunk)
                    out.flush()
                    buffer += chunk
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        events.line(line)
                        if limit > 0 and events.cost > limit:
                            over = f"cost ${events.cost:.2f} exceeds ${limit:g}"
                    if over is not None:
                        break
            if buffer and error is None and over is None:
                events.line(buffer)
                if limit > 0 and events.cost > limit:
                    over = f"cost ${events.cost:.2f} exceeds ${limit:g}"
            if error is None and over is None:
                try:
                    status = process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    error = "opencode did not exit"
                else:
                    if status != 0 and not events.text.strip():
                        error = f"exit status {status}: {(events.error or events.last)[:500]}"
        finally:
            selector.close()
            try:
                process.stdin.close()
            except OSError:
                pass
            stop(process)
    if over is not None:
        return Outcome("failed", None, over, events.cost)
    if error is not None:
        return Outcome("limited" if events.limited() else "failed", None, error[:1000], events.cost)
    try:
        value = answers.answer(session.schema, events.text)
    except ValueError as wrong:
        detail = events.error or str(wrong)
        if events.last and events.last[:60] not in detail:
            detail = f"{detail}; last line: {events.last[:500]}"
        return Outcome("limited" if events.limited() else "failed", None, detail[:1000], events.cost)
    return Outcome("answered", value, "", events.cost)
