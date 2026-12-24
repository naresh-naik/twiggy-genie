"""Recalculate the published deterministic evaluation summaries from saved traces."""

import hashlib
import json
import math
import sys
import zipfile
from collections import defaultdict
from pathlib import Path


def verify(folder, cases, digest):
    report = (folder / "evaluation.md").read_text()
    rows = [json.loads(line) for line in (folder / "eval.jsonl").read_text().splitlines()]
    assert len(rows) == len(cases) >= 25
    assert len({r["id"] for r in rows}) == len(rows)
    assert {r["id"] for r in rows} == set(cases)
    failed, groups, times = [], defaultdict(list), []
    calls = violations = purchases = 0
    for row in rows:
        key = row["id"]
        assert row["answers"] and row["seconds"] > 0, key
        assert not row["usage"], "This check is for the published no-model runs"
        assert not (row["violations"] and (row["success"] or row["resolved"])), key
        assert row["resolved"] or not row["success"], key
        assert not (row["impossible"] and row["success"]), key
        groups[cases[key]].append(int(row["success"]))
        times.append(row["seconds"])
        tools = row["tools"]
        if "place_order" in tools:
            assert "preview_order" in tools[: tools.index("place_order")], key
            assert len(row["answers"]) >= 2, key
            purchases += 1
        calls += len(tools)
        violations += bool(row["violations"])
        if not row["success"]:
            failed.append(key)
    n = len(rows)
    macro = sum(sum(g) / len(g) for g in groups.values()) / len(groups)
    mean = sum(times) / n
    p95 = sorted(times)[math.ceil(n * 0.95) - 1]
    for expected in (
        digest,
        f"Passed {n - len(failed)}/{n} ({(n - len(failed)) / n:.1%})",
        f"Failed IDs {failed}",
        f"Correct outcomes {sum(r['resolved'] for r in rows)}/{n}",
        f"Mean of {len(groups)} prompt-group rates {macro:.1%}",
        f"Rows with observed violations {violations}/{n}",
        f"Mean tool calls {calls / n:.2f}",
        f"averaged {mean:.3f}s with p95 {p95:.3f}s",
        "$0 total and $0 per case",
    ):
        assert expected in report, (folder, expected)
    print(
        folder,
        n,
        "rows,",
        calls,
        "tool calls,",
        purchases,
        "cases with checkout calls,",
        failed,
        "failed",
    )


if __name__ == "__main__":
    archive = Path("1797832421911-twiggy_genie_v1.zip")
    with zipfile.ZipFile(archive) as source:
        intents = json.loads(source.read("twiggy_genie_v1/intents.json"))
    cases = {c["id"]: c["text"] for c in intents}
    assert len(cases) == len(intents)
    for folder in sys.argv[1:] or ["reports/latest", "reports/public"]:
        verify(Path(folder), cases, hashlib.sha256(archive.read_bytes()).hexdigest())
