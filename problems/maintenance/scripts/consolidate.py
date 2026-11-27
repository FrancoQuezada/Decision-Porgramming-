"""Export saved Phase 3 repetitions and summarize medians within each instance."""
import argparse
import csv
import hashlib
from collections import defaultdict
from pathlib import Path
from statistics import median

PROBLEM = Path(__file__).resolve().parents[1]
ROOT = PROBLEM.parents[1]
DEST = PROBLEM / "results"
ARCHIVE = ROOT / "local_archive"


def load(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def save(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def export():
    src = ARCHIVE / "experiments/results/phase3/benchmarks.csv"
    rows = load(src)
    checksum = hashlib.sha256(src.read_bytes()).hexdigest()
    for index, row in enumerate(rows, start=1):
        row.update(source_file=src.relative_to(ROOT), source_record=index, source_sha256=checksum)
    save(DEST / "results_by_instance.csv", rows)


def summarize():
    groups = defaultdict(list)
    for row in load(DEST / "results_by_instance.csv"):
        groups[row["case"], row["variant"]].append(row)
    summary = []
    for (case, variant), rows in sorted(groups.items()):
        first = rows[0]
        if len({(r["instance_sha256"], r["objective_exact"]) for r in rows}) != 1:
            raise ValueError(f"Repeated observations differ: {case}, {variant}")
        summary.append(dict(case=case, variant=variant, stages=first["stages"], pattern=first["pattern"],
                            relaxation=first["relaxation"], repetitions=len(rows), instance_sha256=first["instance_sha256"],
                            objective_exact=first["objective_exact"], median_seconds=median(float(r["total_time"]) for r in rows),
                            median_nodes=median(int(r["bb_nodes"]) for r in rows)))
    save(DEST / "summary.csv", summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--from-archive", action="store_true")
    DEST.mkdir(parents=True, exist_ok=True)
    if p.parse_args().from_archive:
        export()
    summarize()
