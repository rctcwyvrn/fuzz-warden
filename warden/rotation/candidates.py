"""What could run next, from the store."""

import sqlite3
from dataclasses import dataclass

from warden.config import Config
from warden.rotation.score import History, score

LATEST = """
select t.*, b.package, b.store_path, b.commit_id from targets t join builds b on b.id = t.build_id
where b.id = (select id from builds where package = b.package order by built_at desc, id desc limit 1)
"""


@dataclass(frozen=True)
class Candidate:
    target: sqlite3.Row
    variant: str
    score: float


def skipped(config: Config, target: sqlite3.Row) -> bool:
    package = config.packages.get(target["package"])
    return package is not None and target["key"].removeprefix(f"{target['package']}/") in package.skip


def quarantined(conn: sqlite3.Connection, target_id: int, variant: str, limit: int) -> bool:
    last = conn.execute(
        "select state from leases where target_id = ? and variant = ? and state in"
        " ('ended','failed') order by id desc limit ?", (target_id, variant, limit),
    ).fetchall()
    return len(last) == limit and all(row["state"] == "failed" for row in last)


def candidates(conn: sqlite3.Connection, config: Config, now: float) -> list[Candidate]:
    """The best first. Without what runs already or has failed too often."""
    result = []
    for target in conn.execute(LATEST).fetchall():
        if target["package"] not in config.packages or skipped(config, target):
            continue
        live = [row["variant"] for row in conn.execute(
            "select variant from leases where target_id = ? and state in"
            " ('starting','running','ending')", (target["id"],))]
        for variant in config.variants.values():
            if (variant.name in live or variant.name in config.packages[target["package"]].without
                    or quarantined(conn, target["id"], variant.name, config.max_failures)):
                continue
            past = conn.execute(
                "select ended_at, edges, first_edges, cpu_seconds from leases where target_id = ?"
                " and variant = ? and state in ('ended','failed') order by id desc limit 2",
                (target["id"], variant.name)).fetchall()
            history = History(
                weight=variant.weight,
                hours_since=(now - past[0]["ended_at"]) / 3600 if past else None,
                new_edges=sum((p["edges"] or 0) - (p["first_edges"] or 0) for p in past),
                cpu_hours=sum(p["cpu_seconds"] for p in past) / 3600,
                running=len(live),
            )
            result.append(Candidate(target, variant.name, score(history, config.max_gap_hours)))
    return sorted(result, key=lambda c: (-c.score, c.target["key"], c.variant))
