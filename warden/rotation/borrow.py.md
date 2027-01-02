---
name: borrow
---

The gate measures one thing per core, so with the agent's only core a change can wait for hours. More cores of its own would stand idle most of the day. So the gate borrows some from the daemon while it runs.

```py-sig
def lent(config: Config) -> ContextManager[frozenset[int]]
def away(config: Config) -> frozenset[int]
def borrowed(conn, config: Config, say=..., patience: float = PATIENCE) -> ContextManager[Config]
```

```requires
lent: the caller holds the daemon's lock
borrowed: the caller is `apart`
the daemon and the agent were started with the same [agent].borrow
```

```ensures
without [agent].borrow, nothing is borrowed and no file is made
borrowed yields the agent's cores and those of [agent].borrow on which no lease is live
no lease starts on a borrowed core until it is given back
a daemon that does not free its cores costs at most [patience], and the gate goes on with fewer
if the borrower dies, the next round of the daemon uses the cores again
afterwards the process may use the cores that it could before
```

```test
borrow: (a daemon with a fuzzer on the core) => it ends without blame, the core stays free, and is filled again   # tests/test_borrow.py::test_daemon_gives_and_takes
dies: (the borrower is killed) => nothing is lent   # tests/test_borrow.py::test_a_dead_borrower
late: (no daemon frees the core) => the agent's own cores   # tests/test_borrow.py::test_goes_on_without
round: (a round of the daemon is not over) => no claim   # tests/test_borrow.py::test_no_claim_in_a_round
```

## Implementation

The claim is a file lock and not a row of the store, as the kernel drops it if the agent dies. The daemon holds the same lock, shared, for each round. Without that, it could see that nobody borrows, and start a fuzzer after the gate has found the core free.

`away` reads /proc/locks, so that `status` and the dashboard never stand in the way of either.

If an agent is killed, test runs of its gate can go on for some minutes beside the fuzzers that come back. They have a limit of their own.

A campaign whose lease ended early goes on from its directory when it gets its next one.
