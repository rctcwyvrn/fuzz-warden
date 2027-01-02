"""python -m warden [--config FILE] build|verify|planted|gate|job|jobs|unshelve|budget|setup-agents|agent|summarize|service|findings|daemon|crashes|status|tui|answer|drain|resume|soak"""

import argparse
import os
import sys
import time
from pathlib import Path

from warden.build.build import build
from warden.cli.agent import add_job, agent
from warden.cli.answer import answers
from warden.cli.budget import budget
from warden.cli.crashes import crashes
from warden.cli.drain import drain, resume
from warden.cli.gate import gate
from warden.cli.jobs import in_full
from warden.cli.jobs import listing as jobs
from warden.cli.planted import planted
from warden.cli.status import status
from warden.cli.summarize import summaries
from warden.cli.unshelve import unshelve
from warden.cli.verify import verify
from warden.config import load
from warden.daemon import run
from warden.report.report import place
from warden.service.service import ACTIONS, service
from warden.setup.setup import setup
from warden.soak.soak import soak
from warden.store.schema import open_store
from warden.tui.screen import tui
from warden.work.findings import listing


def main() -> None:
    os.umask(0o077)
    parser = argparse.ArgumentParser(prog="warden")
    parser.add_argument("--config", type=Path, default=Path("warden.toml"))
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("build", help="build the configured packages from a commit")
    b.add_argument("--revision", default="main")
    v = commands.add_parser("verify", help="start every target once, until it is seen to work")
    v.add_argument("package", nargs="*")
    v.add_argument("--variant", default="plain")
    p = commands.add_parser("planted", help="show that each check notices the bug planted for it")
    p.add_argument("bug", nargs="*", help="PACKAGE or PACKAGE/BUG; all by default")
    p.add_argument("--revision", default="main")
    p.add_argument("--seconds", type=float, default=120, help="for each bug")
    g = commands.add_parser("gate", help="judge a change to the harnesses, and merge nothing")
    g.add_argument("head")
    g.add_argument("--base", default="main")
    g.add_argument("--compare-seconds", type=float, default=60, help="for each of four runs of a target")
    g.add_argument("--hunt-seconds", type=float, default=300, help="for each planted bug")
    j = commands.add_parser("job", help="add a job for the agent")
    for name in ("package", "subject", "goal", "evidence"):
        j.add_argument(name)
    w = commands.add_parser("jobs", help="what came of the agents' jobs; can describe unreported bugs")
    w.add_argument("number", nargs="?", type=int)
    n = commands.add_parser("unshelve", help="list the jobs that failed twice, or let the agents try some of them again")
    n.add_argument("number", nargs="*", type=int)
    n.add_argument("--because", help="what has changed since; the next agent reads it")
    o = commands.add_parser("budget", help="what the agents have used of their limits in 24 hours")
    o.add_argument("--reset", nargs="*", metavar="NAME", help="count from now on: planner, workers, summaries, dollars; all by default")
    commands.add_parser("setup-agents", help="choose a primary and a fallback model for each agent")
    a = commands.add_parser("agent", help="work on the jobs, and judge what comes of it")
    a.add_argument("--once", action="store_true")
    z = commands.add_parser("summarize", help="write the status of the campaign for the tui, regularly and after each job")
    z.add_argument("--once", action="store_true")
    u = commands.add_parser("service", help="run the daemon or the agents as units of systemd")
    u.add_argument("action", choices=ACTIONS)
    u.add_argument("which", nargs="*", help="daemon, agent or summarize; by default the daemon, and for status all")
    f = commands.add_parser("findings", help="what triage decided; can describe unreported bugs")
    f.add_argument("number", nargs="?", type=int)
    d = commands.add_parser("daemon", help="run fuzzers until stopped")
    d.add_argument("--hours", type=float)
    c = commands.add_parser("crashes", help="put new crashes and hangs into groups")
    c.add_argument("--minutes", type=float, default=60)
    c.add_argument("--cpu", type=int, help="one that runs no fuzzer by default")
    commands.add_parser("status", help="what runs now")
    commands.add_parser("tui", help="watch everything in the terminal, and talk to the planner; can show unreported bugs")
    commands.add_parser("answer", help="answer what waits in the chat with the planner; the tui does this by itself")
    commands.add_parser("drain", help="end all leases, and start no more")
    commands.add_parser("resume", help="undo drain")
    s = commands.add_parser("soak", help="break things on purpose while a daemon runs, then report")
    s.add_argument("--hours", type=float, default=24)
    s.add_argument("--every-minutes", type=float, default=60)
    s.add_argument("--daemon-unit", default="warden-daemon.service")
    args = parser.parse_args()
    if args.command == "setup-agents":
        setup(args.config)
        return
    config = load(args.config)
    match args.command:
        case "build":
            conn = open_store(config.state)
            for package in config.packages:
                print(package, build(conn, config, package, args.revision))
        case "verify":
            raise SystemExit(0 if verify(config, args.package, args.variant) else 1)
        case "planted":
            raise SystemExit(0 if planted(config, args.bug, args.revision, args.seconds) else 1)
        case "gate":
            raise SystemExit(0 if gate(config, args.head, args.base, args.compare_seconds, args.hunt_seconds) else 1)
        case "job":
            add_job(config, args.package, args.subject, args.goal, args.evidence)
        case "jobs":
            conn = open_store(config.state)
            print(jobs(conn, time.time()) if args.number is None else in_full(conn, args.number))
        case "unshelve":
            print(unshelve(open_store(config.state), args.number, args.because))
        case "budget":
            print(budget(open_store(config.state), config, args.reset))
        case "agent":
            if config.agent is None and sys.stdin.isatty() and setup(args.config):
                config = load(args.config)
            agent(config, args.config, args.once)
        case "summarize":
            summaries(config, args.once)
        case "service":
            raise SystemExit(0 if service(config, args.config, args.action, args.which) else 1)
        case "findings":
            print(listing(open_store(config.state), args.number))
            if args.number and (kept := place(config, args.number)).exists():
                print(f"\nreport: {kept}")
        case "daemon":
            run(config, hours=args.hours)
        case "crashes":
            print(crashes(config, args.minutes, args.cpu))
        case "status":
            print(status(config))
        case "tui":
            tui(config, args.config)
        case "answer":
            answers(config)
        case "drain":
            print(drain(config))
        case "soak":
            soak(config, args.hours, args.every_minutes, args.daemon_unit)
        case "resume":
            resume(config)


if __name__ == "__main__":
    main()
