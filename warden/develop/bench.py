"""What an agent can do besides editing files: each public method is one of its tools."""

import dataclasses
import re
from dataclasses import dataclass
from pathlib import Path

from warden.agent.serve import Tool
from warden.build.attempt import attempt
from warden.campaign.short import short
from warden.config import Config
from warden.crashes.error import error_of
from warden.crashes.reached import harness_directories
from warden.develop import unreached as report
from warden.develop.restore import restore
from warden.develop.tree import commit
from warden.develop.workspace import Workspace
from warden.gate import change
from warden.gate.measure import branches_in, coverage, ignored
from warden.gate.own import own
from warden.planted.bug import bugs
from warden.planted.build import build_all
from warden.planted.hunt_all import hunt_all
from warden.planted.replay import replay
from warden.rotation.lease import directory
from warden.target.discover import Target, discover

VARIABLE = re.compile(r"[A-Z0-9_]+_(TRACE|KNOWN|STATES)")
LONGEST_RUN = 120
CRASHES = 10


@dataclass
class Bench:
    config: Config
    workspace: Workspace
    package: str
    base: str
    built: Path | None = None
    made: str | None = None  # the commit that [built] is from

    def _commit(self) -> str:
        made = commit(self.config.source, self.base, self.workspace.repository, "An attempt")
        if wrong := [p for p in change.problems(change.changed(self.config.source, self.base, made)) if p != "nothing was changed"]:
            raise ValueError("the gate would refuse these:\n" + "\n".join(wrong))
        return made

    def _targets(self) -> dict[str, Target]:
        if self.built is None:
            raise ValueError("build first")
        return {t.key.removeprefix(f"{self.package}/"): t for t in discover(self.package, self.built)}

    def _target(self, name: str) -> Target:
        targets = self._targets()
        if name not in targets:
            raise ValueError(f"no such target; there are {', '.join(targets)}")
        return targets[name]

    def _campaign(self, target: Target) -> Path:
        return self.workspace.campaigns / target.key.replace("/", "_").replace(" ", "_")

    def _campaign_out(self, target: Target) -> Path:
        out = self._campaign(target) / "out"
        if out.is_dir() and (self._campaign(target) / "commit").read_text() == self.made:
            return out
        raise ValueError("fuzz this target first; the last run was with another build")

    def _longest(self, target: Target) -> Path:
        """What the daemon has run for days, if it is of this very build."""
        long = directory(self.config, str(self.built), target.key) / "out"
        return long if any(long.glob("*/queue/id:*")) else self._campaign_out(target)

    def _own(self) -> frozenset[str]:
        return own(self.config.source, self.made, self.built)

    def build(self) -> str:
        self.built, made = None, self._commit()
        done = attempt(self.config.source, made, self.package, self.workspace.home / "roots" / self.package)
        if done.path is None:
            raise ValueError(f"it does not build:\n{done.log}")
        self.built, self.made = done.path, made
        return "built. Targets:\n" + "\n".join(self._targets())

    def fuzz(self, target: str, seconds: int) -> str:
        chosen, home = self._target(target), self._campaign(self._target(target))
        if not 10 <= seconds <= LONGEST_RUN:
            raise ValueError(f"seconds: from 10 to {LONGEST_RUN}")
        stats = short(self.config, self.package, chosen, self.built, home, self.config.cores[0], seconds)
        (home / "commit").write_text(self.made)
        reached = branches_in(coverage(self.built, chosen, home / "out"), ignored(self.built, files=self._own()))
        speed = float(stats["execs_done"]) / max(1.0, float(stats["run_time"]))
        said = [f"{stats['execs_done']} runs, {speed:.0f} per second, stability {stats['stability']}",
                f"{stats['corpus_count']} inputs kept, {len(reached)} branches of the library and its parsers reached"]
        crashes, seen = sorted((home / "out/plain/crashes").glob("id:*")), {}
        for crash in crashes[:CRASHES * 3]:
            passes, output = replay(self.built, chosen.fuzzer, chosen.location, crash)
            seen.setdefault("does not fail again" if passes else error_of(self.built, output), crash.name)
        said += [f"{len(crashes)} crashes; kinds of error, each with one to replay:" if seen else "no crashes"]
        return "\n".join(said + [f"- {error}\n  {name}" for error, name in list(seen.items())[:CRASHES]])

    def replay(self, target: str, crash: str, variables: list[str]) -> str:
        chosen = self._target(target)
        if wrong := [v for v in variables if not VARIABLE.fullmatch(v)]:
            raise ValueError(f"only variables like RPC_TRACE can be set, not {wrong}")
        known = {path.name: path for path in self.workspace.saved.glob("*")}
        if crash not in known:
            known = {path.name: path for path in (self._campaign_out(chosen) / "plain/crashes").glob("id:*")}
        if crash not in known:
            raise ValueError("no such crash in the last run of this target")
        passes, output = replay(self.built, chosen.fuzzer, chosen.location, known[crash], dict.fromkeys(variables, "1"))
        return ("it passes\n" if passes else "it fails\n") + output

    def unreached(self, target: str, file: str) -> str:
        chosen = self._target(target)
        files = report.by_file(coverage(self.built, chosen, self._longest(chosen)), harness_directories(self.built), self._own())
        return report.lines(files, file, self.workspace.library) if file else report.summary(files)

    def planted(self, bug: str, seconds: int) -> str:
        if not 10 <= seconds <= 300:
            raise ValueError("seconds: from 10 to 300")
        made = self._commit()
        found = [b for b in bugs(self.config.source, made, [self.package]) if b.name == bug]
        if not found:
            raise ValueError(f"there is no planted/{self.package}/{bug}.patch")
        # Hunts keep their files in the state directory. This one's are the attempt's own.
        config = dataclasses.replace(self.config, state=self.workspace.home / "hunts")
        built = build_all(config, made, found)
        if built[self.package] is None:
            raise ValueError("the harness does not build; the tool build says why")
        if built[f"{self.package}/{bug}"] is None:
            done = attempt(self.config.source, made, f"planted.{self.package}.{bug}", self.workspace.home / "roots" / "planted")
            raise ValueError(f"it does not build with the bug:\n{done.log}")
        outcome = hunt_all(config, found, built, seconds)[f"{self.package}/{bug}"]
        return f"noticed after {outcome.seconds:.0f} s" if outcome.noticed else f"NOT noticed after {outcome.seconds:.0f} s: {outcome.detail}"

    def restore(self, file: str) -> str:
        return "as before:\n" + "\n".join(restore(self.config.source, self.base, self.workspace.repository, file))


def tools(bench: Bench) -> list[Tool]:
    text, number = {"type": "string"}, {"type": "integer"}
    target = {"type": "string", "description": "as `build` lists it"}
    return [
        Tool("build", "Builds the harness from the files as they are now, and lists its targets. Takes a minute or so.", {}, bench.build),
        Tool("fuzz", f"Fuzzes one target for 10 to {LONGEST_RUN} seconds, from nothing. Says how fast and stable it is, how much of"
             " the library it reaches, and what failed.", {"target": target, "seconds": number}, bench.fuzz),
        Tool("replay", "Runs a crash of the last `fuzz`, or an input that the task names, once more, and shows what it prints.",
             {"target": target, "crash": text, "variables": {"type": "array", "items": text, "description":
              "to set to 1, such as RPC_TRACE; may be empty"}}, bench.replay),
        Tool("unreached", "Which branches of the library were not reached: by the long campaigns if they ran this very build, and"
             " otherwise by your last `fuzz` of the target.",
             {"target": target, "file": {"type": "string", "description": "one of the library's files, or empty for a summary of all"}},
             bench.unreached),
        Tool("planted", "Fuzzes the library with planted/PACKAGE/BUG.patch in it, and says if the harness notices. Takes a minute"
             " more than `seconds`, for the first inputs.", {"bug": {"type": "string", "description": "the name without .patch"},
                                                             "seconds": number}, bench.planted),
        Tool("restore", "Puts a file of the harness repository back as it was before anybody worked on this job, and removes it if it is new.",
             {"file": {"type": "string", "description": "such as planted/PACKAGE/BUG.patch, or empty for every file that was changed"}},
             bench.restore),
    ]
