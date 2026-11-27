"""Recover archived Oil campaigns, or rebuild stratified summaries from the public CSVs."""
import argparse
import csv
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "local_archive"
RESULTS = ARCHIVE / "experiments/results"
EX = "oil_wildcatter"
SEQ = "sequential_oil_wildcatter"
CASES = {
    "original": ["sequential_cplex/20261110_baseline", "sequential_cplex_extension/20261110_no_size_guards"],
    "informative": ["sequential_informative_2026_11/execution", "sequential_cir_comparison/20261111_combined_cir_v1",
                    "sequential_cir_consolidated/20261112_v1"],
}
METHODS = {
    EX: {"RDP Corrected": ("RDP", "CPLEX-Default"), "RJT": ("RJT", "CPLEX-Default"),
         "IRBB probing": ("IR-B&B", "none")},
    SEQ: {"rdp": ("RDP", "CPLEX-Default"), "rjt": ("RJT", "CPLEX-Default"),
          "cir": ("IR-B&B CIR", "none")},
}


def active_method(problem, row):
    entry = METHODS[problem].get(row["method"])
    if entry is None or row["solver_configuration"] != entry[1]:
        return None
    if row["method"] == "cir" and (row["variant"] != "cir" or row.get("bound")):
        return None
    return entry[0]


GROUP = ["campaign", "scientific_protocol", "operational_epoch", "family", "tests", "profile",
         "method", "solver_configuration", "time_limit_seconds"]


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, list(dict.fromkeys(k for row in rows for k in row)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


@lru_cache(None)
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(None)
def read_json(path):
    return json.loads(path.read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def provenance(folder, path):
    env = read_json(folder / "environment.json")
    return dict(source_file=path.relative_to(ROOT).as_posix(), source_sha256=digest(path),
                protocol_file=(folder / "protocol.json").relative_to(ROOT).as_posix(),
                protocol_file_sha256=digest(folder / "protocol.json"), code_commit=env.get("root_commit"),
                working_tree_dirty=bool(env["root_status"].strip()) if "root_status" in env else None,
                cpu=env.get("cpu_model"), environment_sha256=digest(folder / "environment.json"))


def verify_input(row, job, problem, family):
    instance = ARCHIVE / row["instance_file"]
    sha = digest(instance)
    expected = [row["instance_hash"], job.get("file_sha256"), job.get("instance_file_sha256")]
    require(all(x == sha for x in expected if x), f"Input checksum mismatch: {instance}")
    catalog = ROOT / "problems" / problem / "instances" / family
    if family == "informative":
        require(digest(catalog / instance.name) == sha, f"Published input differs: {instance}")
    row["instance_sha256"] = sha
    row["instance_file"] = instance.relative_to(ROOT).as_posix()


def ex_ante():
    # The dated selection supersedes exactly the five earlier M=7 default attempts.
    selected = RESULTS / "consolidated/20261103T133149867646Z/resultados_actuales_oil.csv"
    rows = read_csv(selected)
    require(len(rows) == 430, "Incomplete ex-ante selection")
    for row in rows:
        family = row["dataset"]
        path = ARCHIVE / row["source_file"]
        j = read_json(path)
        require(digest(path) == row["source_sha256"], f"Archived job changed: {path}")
        require(all(str(j[k]) == row[k] for k in ("job_id", "status", "instance_hash", "seed", "tests")),
                f"Selected record disagrees with job: {path}")
        folder = path.parents[1]
        row.update(provenance(folder, path))
        row.update(family=family, feasibility_status=j.get("feasibility_status"),
                   attempted=j.get("attempted"), bound_evaluations=j.get("bound_evaluations"),
                   julia_version=j.get("julia_version"), solver_version=j.get("solver_version"),
                   selection_sha256=digest(selected))
        if not row["time_limit_seconds"]:
            row["time_limit_seconds"] = read_json(folder / "protocol.json")["scientific"]["configuration"]["time_seconds"]
        verify_input(row, j, EX, family)
        yield row


def sequential(family):
    for campaign in CASES[family]:
        folder = RESULTS / campaign
        plan = folder / "plan.json"
        jobs = read_json(plan)
        ids = {j["job_id"] for j in jobs}
        require(len(ids) == len(jobs) and all(p.stem in ids for p in (folder / "jobs").glob("*.json")), campaign)
        for planned in jobs:
            path = folder / "jobs" / (planned["job_id"] + ".json")
            saved = read_json(path) if path.is_file() else {}
            require(all(saved.get(k, planned[k]) == planned[k] for k in
                        ("instance_hash", "instance_id", "method", "seed", "tests", "job_id")), str(path))
            j = dict(planned, **saved)
            row = {k: j.get(k) for k in ("instance_id", "instance_hash", "seed", "tests", "profile", "job_id",
                   "method", "variant", "bound", "solver", "solver_configuration", "status", "feasibility_status",
                   "attempted", "attempt", "objective_exact", "policy_value_exact", "bound_scope", "relative_gap",
                   "absolute_gap", "lower_bound_exact", "upper_bound_exact", "preprocessing_seconds",
                   "construction_seconds", "optimization_seconds", "solver_seconds", "process_wall_seconds",
                   "elapsed_censored_seconds", "milp_nodes", "bound_evaluations", "cache_hits", "cache_misses",
                   "termination_reason", "julia_version", "solver_version", "computation_threads",
                   "pruned_nodes", "expanded_nodes", "evaluations", "policy_evaluations", "bound_policy_evaluations",
                   "root_certificates", "root_lower_bound", "root_upper_bound", "bound_time", "evaluation_time",
                   "incumbent_updates", "maximum_depth", "maximum_stack_size", "unreachable_decisions_eliminated",
                   "variables", "constraints", "shift", "native_mip_gap", "raw_status", "policy_sha256",
                   "allocated_bytes", "peak_observed_rss_bytes", "compilation_seconds", "validation_seconds")}
            row.update(family=family, campaign=campaign, time_limit_seconds=j.get("time_seconds"),
                       instance_file=j["instance"], elapsed_seconds=j.get("elapsed"), search_nodes=j.get("irbb_nodes"),
                       physical_certified_optimal=j.get("certified_optimal"), physical_value=j.get("policy_value"),
                       lower_bound=j.get("best_feasible_objective"), upper_bound=j.get("best_upper_bound"),
                       operational_epoch=j.get("operational_epoch"), scientific_protocol=j.get("scientific_protocol_sha256"))
            row.update({"cir_"+k: v for k, v in j.get("cir", {}).items()})
            if not saved:
                row["status"] = "MISSING_RECORD"
            row.update(provenance(folder, path if saved else plan))
            verify_input(row, j, SEQ, family)
            yield row


def yes(value):
    return str(value).lower() == "true"


def certified(row):
    return yes(row.get("physical_certified_optimal")) and row["status"] == "OPTIMAL"


def exact(row):
    v = row.get("policy_value_exact") or row.get("objective_exact")
    return Fraction(v.replace("//", "/")) if v else None


def compatible_key(row):
    return tuple(str(row[k] or "") for k in GROUP if k not in ("method", "solver_configuration"))


def summary(rows):
    groups = defaultdict(list)
    references = {}
    hashes = {}
    values = {}
    for r in rows:
        ident = (r["family"], r["instance_id"])
        require(hashes.setdefault(ident, r["instance_sha256"]) == r["instance_sha256"], f"Input identity: {ident}")
        key = tuple(str(r[k] or "") for k in GROUP)
        groups[key].append(r)
        if certified(r) and exact(r) is not None:
            require(values.setdefault(r["instance_sha256"], exact(r)) == exact(r), f"Certified policies disagree: {ident}")
            if r.get("algorithm") == "corrected" or r["method"] == "rdp":
                if r["solver_configuration"] == "CPLEX-Default" and r.get("elapsed_seconds"):
                    references[compatible_key(r), r["instance_sha256"]] = r
    for key, group in sorted(groups.items()):
        stat = Counter(r["status"] for r in group)
        complete = [r for r in group if certified(r)]
        def numbers(records, field):
            return [float(r[field]) for r in records if r.get(field) not in ("", None)]
        times = numbers(complete, "elapsed_seconds")
        gaps = numbers(group, "relative_gap")
        nodes = [float(v) for r in complete for v in [r.get("search_nodes") if r.get("search_nodes")
                 not in (None, "") else r.get("milp_nodes")] if v not in (None, "")]
        ratios = []
        for r in complete:
            ref = references.get((compatible_key(r), r["instance_sha256"]))
            if ref and r.get("elapsed_seconds") and float(r["elapsed_seconds"]) > 0 and exact(r) == exact(ref):
                ratios.append(float(ref["elapsed_seconds"]) / float(r["elapsed_seconds"]))
        yield dict(zip(GROUP, key), planned=len(group), observed=len(group)-stat["MISSING_RECORD"],
                   attempted=sum(yes(r.get("attempted")) for r in group), physical_optimal=len(complete),
                   physical_feasible=sum(r.get("feasibility_status")=="FEASIBLE_EXACT_POLICY" for r in group),
                   nominal_only_optimal=sum(yes(r.get("nominal_model_only")) and r["status"]=="OPTIMAL" for r in group),
                   timeouts=stat["TIME_LIMIT"], errors=stat["ERROR"], missing=stat["MISSING_RECORD"],
                   status_counts=json.dumps(dict(sorted(stat.items())),sort_keys=True),
                   timed_optima=len(times), mean_seconds=statistics.mean(times) if times else None,
                   median_seconds=statistics.median(times) if times else None, gap_count=len(gaps),
                   mean_relative_gap=statistics.mean(gaps) if gaps else None, node_count=len(nodes),
                   mean_nodes=statistics.mean(nodes) if nodes else None, speedup_pairs=len(ratios),
                   median_speedup_vs_rdp_default=statistics.median(ratios) if ratios else None)


TABLE_NAMES = {
    (EX, "original"): "Extended Oil Wildcatter — Original instances",
    (EX, "informative"): "Extended Oil Wildcatter — Informative instances",
    (SEQ, "original"): "Sequential Extended Oil Wildcatter — Original instances",
    (SEQ, "informative"): "Sequential Extended Oil Wildcatter — Informative instances",
}


def main_table(problem, family, rows):
    catalog = ROOT / "problems" / problem / "instances" / family / "catalog.csv"
    sizes = sorted({int(row["tests"]) for row in read_csv(catalog)})
    methods = list(dict.fromkeys(name for name, _ in METHODS[problem].values()))
    table = []
    for size in sizes:
        cells = []
        for method in methods:
            subset = [r for r in rows if int(r["tests"]) == size and active_method(problem, r) == method]
            planned = {r["instance_sha256"] for r in subset}
            if not planned:
                cells.append("—")
                continue
            optimal = [r for r in subset if certified(r)]
            require(len({r["instance_sha256"] for r in optimal}) == len(optimal),
                    "Competing certified timings for one planned instance")
            times = defaultdict(list)
            for row in optimal:
                if row.get("elapsed_seconds") not in ("", None):
                    key = (row["campaign"], row["scientific_protocol"], row["operational_epoch"])
                    times[key].append(float(row["elapsed_seconds"]))
            means = [f"{statistics.mean(values):.3f}" for _, values in sorted(times.items())]
            time = " / ".join(means) or "—"
            cells.append(f"{time} ({len(optimal)}/{len(planned)})")
        table.append([str(size), *cells])
    return ["M", *methods], table


def publish_tables(tables):
    markdown = ["# Resultados vigentes"]
    tex = []
    for (problem, family), (headers, table) in tables.items():
        title = TABLE_NAMES[problem, family]
        base = f"../problems/{problem}/results/{family}"
        markdown.extend(["", f"## {title}", "",
                         f"[Detalle]({base}/results_by_instance.csv) · [Resumen por protocolo]({base}/summary.csv)", "",
                         "| " + " | ".join(headers) + " |", "| ---: | ---: | ---: | ---: |"])
        markdown.extend("| " + " | ".join(row) + " |" for row in table)
        slash = chr(92)
        def latex_row(row):
            return " & ".join(cell.replace("&", slash+"&").replace("—", "--") for cell in row)+ " " + slash*2
        tex.extend(slash+x for x in ("begin{table}[H]", "centering",
                   "caption{"+title.replace(" — ", " · ")+"}", "begin{tabular}{rrrr}", "toprule"))
        tex.extend([latex_row(headers), slash+"midrule"])
        tex.extend(latex_row(row) for row in table)
        tex.extend([slash+"bottomrule", slash+"end{tabular}", slash+"end{table}", ""])
    methodology = (ROOT / "docs" / "results_methodology.md").read_text().strip()
    newline = chr(10)
    (ROOT / "docs" / "RESULTS.md").write_text(newline.join(markdown) + newline*2 + methodology + newline)
    (ROOT / "paper" / "oil_results.tex").write_text(newline.join(tex))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--from-archive", action="store_true", help="verify saved records and rebuild the active exports")
    args = p.parse_args()
    ex = list(ex_ante()) if args.from_archive else []
    tables = {}
    for problem in (EX, SEQ):
        for family in CASES:
            folder = ROOT / "problems" / problem / "results" / family
            detail = folder / "results_by_instance.csv"
            if args.from_archive:
                records = [r for r in ex if r["family"] == family] if problem == EX else list(sequential(family))
                write_csv(detail, [r for r in records if active_method(problem, r)])
            rows = read_csv(detail)
            require(all(active_method(problem, r) for r in rows), f"Archived method in {detail}")
            write_csv(folder / "summary.csv", list(summary(rows)))
            tables[problem, family] = main_table(problem, family, rows)
            print(problem, family, len(rows), sum(certified(r) for r in rows))

    publish_tables(tables)

if __name__ == "__main__":
    main()
