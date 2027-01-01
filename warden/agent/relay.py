"""Bridges an MCP server outside the sandbox to OpenCode inside it."""

import os
import socket
import struct
import subprocess
import sys
import threading
from pathlib import Path

# Run inside bubblewrap by OpenCode; its only job is to carry stdio to the socket.
CLIENT = """
import os, socket, sys, threading
connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
connection.connect("\\0" + sys.argv[1])
def take():
    try:
        while data := os.read(0, 65536):
            connection.sendall(data)
        connection.shutdown(socket.SHUT_WR)
    except OSError:
        pass
def give():
    out = sys.stdout.buffer
    try:
        while data := connection.recv(65536):
            out.write(data)
            out.flush()
    except OSError:
        pass
thread = threading.Thread(target=take, daemon=True)
thread.start()
give()
"""


def ours(connection: socket.socket) -> bool:
    """An abstract socket has no permissions, and every user of the machine can see its name."""
    _, uid, _ = struct.unpack("3i", connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
    return uid == os.getuid()


def serve(connection: socket.socket, command: list[str]) -> None:
    """One OpenCode connection gets one server, in the same process group as this relay."""
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def into_server() -> None:
        try:
            while chunk := connection.recv(65536):
                process.stdin.write(chunk)
                process.stdin.flush()
        except OSError:
            pass
        finally:
            try:
                process.stdin.close()
            except OSError:
                pass

    def out_of_server() -> None:
        try:
            while chunk := os.read(process.stdout.fileno(), 65536):
                connection.sendall(chunk)
        except OSError:
            pass
        finally:
            try:
                connection.shutdown(socket.SHUT_WR)
            except OSError:
                pass
            connection.close()

    up = threading.Thread(target=into_server, daemon=True)
    down = threading.Thread(target=out_of_server, daemon=True)
    up.start()
    down.start()
    down.join()
    up.join(timeout=2)
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def main(argv: list[str] | None = None) -> None:
    """Listen on the abstract SOCKET until killed, telling READY when the first connection can come."""
    args = sys.argv[1:] if argv is None else argv
    name, ready_path, *command = args
    ready = Path(ready_path)
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        listener.bind("\0" + name)
        listener.listen(1)
        ready.write_text("")
        while True:
            connection, _ = listener.accept()
            if ours(connection):
                serve(connection, command)
            else:
                connection.close()
    finally:
        listener.close()


if __name__ == "__main__":
    main()
