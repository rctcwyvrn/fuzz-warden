---
name: apart
---

Campaigns go on while the agent works. A session is light on the CPU, but its test fuzzing and the gate are not, and the gate compares speeds: both sides need cores that nobody else uses.

```py-sig
def with_its_cores(config: Config) -> Config
def apart(config: Config) -> ContextManager[Config]
```

```ensures
the cores of the yielded config are [agent].cores, which the daemon never leases; the gate gets more from `rotation/borrow.py`
exits if the agent, a gate or planted works in this state directory already
without [agent], it is the daemon's lock and all cores
afterwards the process may use the cores that it could before
```

```test
both: (a daemon and the agent) => both get in; (two agents) => the second exits   # tests/test_apart.py::test_locks
campaigns: (a short run on another core) => the daemon's lease goes on   # tests/test_apart.py::test_campaign_goes_on
```

## Implementation

The daemon stops units only by the exact name in its leases, so it never touches the agent's. Both write to the same SQLite file, which waits for the other.

`planted` takes this lock too, besides the daemon's: it uses the same directories as the gate.

Builds are made by nix's own daemon, and are not bound to these cores.
