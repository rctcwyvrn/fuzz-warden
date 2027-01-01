---
name: launch
---

Starts one fuzzer on one core, as a systemd unit of its own. It outlives the daemon.

```py-sig
def launch(l: Launch) -> None
```

```requires
l.unit: not in use
l.variant: names the fuzzer within the campaign's output
```

```ensures
raises if systemd refuses
says nothing about whether the fuzzer works
```

## Implementation

All variants of a campaign write below one `out`, so AFL++ shares their finds. They all are `-S`. The core is set with CPUAffinity because user units cannot set AllowedCPUs. The fuzzer runs in the sandbox, where it sees its directory and `inputs`. `stop` lets afl-fuzz write its last stats; what does not react is killed after 30 s. RuntimeMaxSec ends a lease if no daemon does.
