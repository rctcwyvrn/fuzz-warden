"""Starts one fuzzer as one systemd unit."""

import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from warden.campaign.sandbox import sandbox


@dataclass(frozen=True)
class Launch:
    unit: str
    store_path: Path
    fuzzer: str
    location: str
    variant: str
    args: tuple[str, ...]
    directory: Path
    cpu: int
    memory_max: str
    max_seconds: int
    environment: dict[str, str] = field(default_factory=dict)
    inputs: Path | None = None  # to start from, in place of the usual seeds


def launch(l: Launch) -> None:
    """Returns once systemd has started it. That says nothing about whether it works: see check."""
    (l.directory / "tmp").mkdir(parents=True, exist_ok=True)
    environment = {
        "PATH": os.environ["PATH"],
        "TMPDIR": str(l.directory / "tmp"),
        "AFL_NO_UI": "1",
        # systemd binds it to its core.
        "AFL_NO_AFFINITY": "1",
        "AFL_FUZZER_STATS_UPDATE_INTERVAL": "10",
    } | l.environment
    properties = {
        "WorkingDirectory": l.directory,
        "CPUAffinity": l.cpu,
        "MemoryMax": l.memory_max,
        "MemorySwapMax": 0,
        "LimitCORE": 0,
        "Nice": 10,
        # In case the daemon is not there to end the lease.
        "RuntimeMaxSec": l.max_seconds,
        # This reaches only the sandbox. See stop for how afl-fuzz writes its last stats.
        "KillSignal": "SIGINT",
        "KillMode": "mixed",
        "TimeoutStopSec": 30,
        "StandardOutput": f"truncate:{l.directory}/{l.variant}.log",
        "StandardError": "inherit",
    }
    subprocess.run(
        ["systemd-run", "--user", "--quiet", f"--unit={l.unit}", "--slice=warden.slice"]
        + [f"--property={k}={v}" for k, v in properties.items()]
        + [f"--setenv={k}={v}" for k, v in environment.items()]
        + ["--", *sandbox(
            [l.store_path / "bin/fuzz", l.fuzzer, f"--target={l.location}", "-o", "out", "-S", l.variant, *l.args,
             *(("-i", l.inputs.resolve()) if l.inputs else ())],
            l.directory, (l.inputs,) if l.inputs else ())],
        check=True, capture_output=True, text=True, timeout=90,
    )
