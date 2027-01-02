---
name: holder
---

Says who works in a state directory, for a message that helps.

```py-sig
def holder(path: Path) -> int | None
def unit_of(pid: int) -> str
```

```ensures
the lock is never taken, not even for a moment
a process of another user is not found
```

```test
held: (another process has it, then ends) => its number, then None   # tests/test_service.py::test_holder
```

## Implementation

The kernel lists locks by device and inode, and btrfs shows another device there than `stat`. So the inode is compared, and then whether the process has this very file open. A process closes other files while they are read, which must not make the lock look free.
