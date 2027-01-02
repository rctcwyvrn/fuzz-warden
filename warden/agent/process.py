"""What the programs of all models have in common: what they are told, and that they end with warden."""

import ctypes
import os
import signal

KEPT = ("HOME", "PATH", "USER", "LANG", "XDG_RUNTIME_DIR", "NIX_PATH", "NIX_SSL_CERT_FILE", "SSL_CERT_FILE")
LIBC = ctypes.CDLL(None)
PR_SET_PDEATHSIG = 1


def die_with_parent() -> None:
    LIBC.prctl(PR_SET_PDEATHSIG, signal.SIGKILL)


def kept() -> dict[str, str]:
    return {name: os.environ[name] for name in KEPT if name in os.environ}
