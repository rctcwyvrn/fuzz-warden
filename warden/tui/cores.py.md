---
name: cores
---

What each core does, by looking and not by remembering, as `status` does.

```py-sig
def cores(conn: sqlite3.Connection, config: Config, now: float) -> list[Core]
```

```ensures
a lease whose unit has gone is DEAD, unless it is new, is ending, or ended while we looked
if systemd does not answer, the state is unknown and never DEAD
what is DEAD has no rate
a core without a lease is lent while the gate has borrowed it, and idle otherwise
```

```test
gone: (a unit that is not active) => DEAD          # tests/test_tui.py::test_a_unit_that_has_gone
silent: (systemctl fails) => unknown               # tests/test_tui.py::test_systemd_does_not_answer
```

## Implementation

Samples are read from the end of their table, as many as the leases on these cores can have. The table has no index and grows by a row for each core every ten seconds, for weeks. `query` in `campaign/unit.py` is patient already, so after one failure the other leases are not asked about.
