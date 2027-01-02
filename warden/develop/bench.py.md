---
name: Bench
---

The harness developer's tools. Together with editing files they are all it can do.

```py-sig
@dataclass
class Bench: config: Config; workspace: Workspace; package: str; base: str; built; made
    def build(self) -> str
    def fuzz(self, target: str, seconds: int) -> str
    def replay(self, target: str, crash: str, variables: list[str]) -> str
    def unreached(self, target: str, file: str) -> str
    def planted(self, bug: str, seconds: int) -> str
    def restore(self, file: str) -> str
def tools(bench: Bench) -> list[Tool]
```

```requires
config.unit_prefix: for this attempt only, so that its units can be told from others
the cores of config are free
base: the commit that changes count from; the workspace may start with an earlier attempt's change on top of it
```

```ensures
it works on one package, and runs nothing outside the sandbox but git and nix
names from the agent are looked up in what exists, and never become a path or an argument
results are of the files as they were at the last build, or there is an error that says to build again
what counts as reached is what the gate counts, so without the harness's own files
files that the gate forbids are an error at once
```

```test
bench: (jsonaf: build, fuzz, unreached, replay of nonsense) => results, and errors that help   # tests/test_develop.py::test_bench
```

## Implementation

`unreached` prefers the daemon's campaign of the same build, which has run for days, to a short run.

Errors are exceptions, and `serve` turns them into answers. They say what to do next, since the agent has nothing else to go by.

Builds are of a commit that is on no branch. nix runs what the agent wrote in its own sandbox, and cannot read files outside of the commit when it evaluates.

`planted` has a state directory of its own, as hunts clear the directories that they use.
