"""Recover archived Oil campaigns, or rebuild stratified summaries from the public CSVs."""
import argparse
import csv
import hashlib
import json
import math
import statistics
import os
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts/campaign"))
from missing import INPUT_FIELDS, RESULTS as RUNTIME, STUDIES
from protocol import SCHEMA, signature, digest as current_digest
from run import PROBLEMS, load_plan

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
    staged=path.with_name(path.name+f".{os.getpid()}.tmp")
    with staged.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, list(dict.fromkeys(k for row in rows for k in row)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    staged.replace(path)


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


def active_results(output_root=RUNTIME):
    """Read only validated plans from the four approved campaign directories."""
    for number,(name,problem,family,method,low,high) in STUDIES.items():
        for path in sorted((output_root/name).glob("*/protocol.json")):
            output=path.parent
            protocol=load_plan(output,verify_sources=False)
            meta=protocol.get("metadata") or {}
            require(protocol["schema"]==SCHEMA and meta.get("study")==number, f"Unexpected campaign: {output}")
            result_dir=output/"jobs"
            require(Counter(j["tests"] for j in protocol["jobs"])==Counter({m:5 for m in range(low,high+1)}),
                    f"Campaign replaces or omits instances: {output}")
            catalog=ROOT/"problems"/PROBLEMS[problem]/"instances"/family/"catalog.csv"
            require(current_digest(catalog)==meta["catalog_sha256"], f"Catalog changed: {output}")
            inputs={r["instance_id"]:r for r in read_csv(catalog)}
            protocol_hash=signature(protocol)
            job_ids={j["job_id"] for j in protocol["jobs"]}
            require(len(job_ids)==len(protocol["jobs"]) and all(x.stem in job_ids for x in result_dir.glob("*.json")),
                    f"Unexpected jobs: {output}")
            for job in protocol["jobs"]:
                require(job["method"]==method and job["problem"]==problem and job["dataset"]==family
                        and job["solver_configuration"]==("CPLEX-Default" if method=="rjt" else "none"),
                        f"Unexpected method or configuration: {job['job_id']}")
                instance=inputs[job["instance_id"]]
                require((instance["sha256"],int(instance["seed"]),int(instance["tests"]))==
                        (job["file_sha256"],job["seed"],job["tests"]),
                        f"Instance identity mismatch: {job['job_id']}")
                require(job["instance_hash"]==job["file_sha256"]==current_digest(ROOT/job["instance"]),
                        f"Physical input differs: {job['instance']}")
                source=result_dir/(job["job_id"]+".json")
                result={}
                if source.is_file():
                    result=json.loads(source.read_text())
                    require(all(result.get(k)==job[k] for k in INPUT_FIELDS) and
                            result.get("scientific_protocol_sha256")==protocol_hash and
                            result.get("operational_epoch")==protocol_hash,
                            f"Result differs from plan: {source}")
                    attempt=result.get("attempt")
                    if attempt:
                        attempt_dir=output/"attempts"/job["job_id"]/f"{attempt:04d}"
                        require(current_digest(attempt_dir/"record.json")==current_digest(source),
                                f"Terminal record differs from the saved attempt: {source}")
                        if result.get("policy_sha256"):
                            require(current_digest(attempt_dir/"policy.toml")==result["policy_sha256"],
                                    f"Policy checksum changed: {source}")
                    else:
                        require(result["status"]=="SKIPPED_RESOURCE" and not result["attempted"],
                                f"Missing attempt: {source}")
                    if result.get("certified_optimal"):
                        require(result["status"]=="OPTIMAL" and result["feasibility_status"]=="FEASIBLE_EXACT_POLICY"
                                and result.get("objective_policy_consistent") is True
                                and result.get("consistent_bounds") is True and result.get("policy_sha256"),
                                f"Incomplete certificate: {source}")
                        if job.get("reference_exact"):
                            require(result.get("policy_value_exact")==job["reference_exact"],
                                    f"Exact reference disagrees: {source}")
                else:
                    source=path
                session=result.get("execution_session")
                require(session is None or session.isdecimal(), f"Invalid session identifier: {source}")
                env_path=output/"sessions"/f"{session}.json" if session else output/"environment.json"
                env=read_json(env_path)
                if session:
                    require(env["protocol_sha256"]==protocol_hash, f"Launch environment mismatch: {source}")
                row = dict(campaign=f"{name}/{output.name}", family=family,
                           instance_id=job["instance_id"], instance_hash=job["instance_hash"],
                           instance_sha256=job["file_sha256"], instance_file=job["instance"],
                           job_id=job["job_id"], seed=job["seed"], tests=job["tests"],
                           method="RJT" if method=="rjt" else "cir", variant="cir" if method=="cir" else "",
                           solver_configuration=job["solver_configuration"], profile=instance.get("profile",family),
                           time_limit_seconds=job["time_seconds"], status=result.get("status","PENDING"),
                           physical_certified_optimal=result.get("certified_optimal",False),
                           scientific_protocol=protocol_hash, operational_epoch=protocol_hash,
                           source_file=source.relative_to(ROOT).as_posix(), source_sha256=current_digest(source),
                           protocol_file=path.relative_to(ROOT).as_posix(), protocol_file_sha256=current_digest(path),
                           code_commit=env.get("code_commit"), execution_session=session,
                           environment_sha256=current_digest(env_path), reference_exact=job.get("reference_exact"),
                           reference_sources=json.dumps(job.get("reference_sources",[]),sort_keys=True),
                           memory_reservation_bytes=job["reservation_bytes"])
                fields=("attempt","attempted","termination_reason","feasibility_status","solver","solver_version",
                        "julia_version","cplex_jl_version","computation_threads","warmup_seconds","initialization_seconds","initialization_excluding_warmup_seconds",
                        "construction_seconds","diagram_preprocessing_seconds","preprocessing_seconds","relative_gap",
                        "optimization_seconds","optimizer_time_limit_seconds","solver_seconds","policy_recovery_seconds",
                        "in_procedure_policy_evaluation_seconds","process_wall_seconds","validation_seconds",
                        "compilation_seconds","recompilation_seconds","gc_seconds","native_mip_gap","raw_status",
                        "native_termination_status","native_primal_status","variables","constraints","milp_nodes",
                        "evaluations","bound_evaluations","bound_time","evaluation_time","root_certificates","root_lower_bound","root_upper_bound",
                        "allocated_bytes","peak_observed_rss_bytes","concurrency_max","concurrency_mean",
                        "solve_concurrency_max","solve_concurrency_mean","expanded","pruned","maximum_depth",
                        "cache_hits","cache_misses","objective_exact","policy_value_exact","lower_bound_exact",
                        "upper_bound_exact","bound_scope","absolute_gap","validation_scope","policy_sha256",
                        "consistent_bounds","exact_reference_agreement","elapsed_censored_seconds",
                         "objective_absolute_tolerance","objective_policy_absolute_difference")
                row.update({f:result[f] for f in fields if f in result})
                row.update(elapsed_seconds=result.get("elapsed"), search_nodes=result.get("irbb_nodes"),
                           physical_value=result.get("best_feasible_objective"), nominal_value=result.get("nominal_objective"),
                           lower_bound=result.get("best_feasible_objective"), upper_bound=result.get("best_upper_bound"))
                row.update({"cir_"+k:v for k,v in result.get("cir",{}).items()})
                yield PROBLEMS[problem],family,row


def merge_results(baseline, incoming):
    def key(row):
        return row["campaign"], row["job_id"]
    rows={key(r):r for r in baseline}
    require(len(rows)==len(baseline), "Duplicate result identity")
    for row in incoming:
        old=rows.get(key(row))
        if old and certified(old):
            require(row["status"]=="PENDING" or old["source_sha256"]==row["source_sha256"],
                    "Attempt to replace a published certificate: "+row["job_id"])
            continue
        if not old or old["status"]=="PENDING" or row["status"]!="PENDING":
            rows[key(row)]=row
    return list(rows.values())


def yes(value):
    return str(value).lower() == "true"


def certified(row):
    return yes(row.get("physical_certified_optimal")) and row["status"] == "OPTIMAL"


def exact(row):
    v = row.get("policy_value_exact") or row.get("objective_exact")
    return Fraction(v.replace("//", "/")) if v else None


MILP_OBJECTIVE_ATOL = 0.1


def revalidate_objective(row):
    """Reclassify only independently proven optima rejected solely by the old objective tolerance.

    The source attempt, protocol, values, bounds and timings remain unchanged.
    This is a derived classification, not a new solve or solver certificate.
    """
    if (row.get("method") != "RJT" or
            not row.get("campaign", "").startswith(("extended_original_rjt/", "extended_informative_rjt/")) or
            row.get("status") != "ERROR" or
            row.get("termination_reason") != "OBJECTIVE_POLICY_MISMATCH" or
            row.get("native_termination_status") != "OPTIMAL" or
            row.get("feasibility_status") != "FEASIBLE_EXACT_POLICY" or
            not yes(row.get("consistent_bounds")) or
            not yes(row.get("exact_reference_agreement")) or
            not row.get("policy_sha256") or not row.get("source_sha256") or
            not row.get("policy_value_exact") or not row.get("reference_exact")):
        return False
    try:
        nominal, physical = float(row["nominal_value"]), float(row["physical_value"])
        delta = abs(nominal-physical)
        reference = Fraction(row["reference_exact"].replace("//", "/"))
        policy = Fraction(row["policy_value_exact"].replace("//", "/"))
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False
    if not (math.isfinite(delta) and delta <= MILP_OBJECTIVE_ATOL and policy == reference):
        return False
    row.update(original_validation_status=row["status"],
               original_validation_reason=row["termination_reason"],
               status="OPTIMAL", termination_reason="OPTIMAL_REVALIDATED",
               physical_certified_optimal=True,
               certificate_basis="EXACT_REFERENCE_MATCH_AND_ABSOLUTE_OBJECTIVE_TOLERANCE",
               objective_absolute_tolerance=MILP_OBJECTIVE_ATOL,
               objective_policy_absolute_difference=delta)
    return True


def revalidate_sequential_objective(row, references):
    """Historical RJT exports lack the nominal objective; use an exact CIR certificate.

    Do not invent an objective discrepancy. Preserve the original source and record
    the observed bound width separately from the independent exact certificate.
    """
    if (row.get("method") != "rjt" or row.get("status") != "ERROR" or
            row.get("termination_reason") != "OBJECTIVE_POLICY_MISMATCH" or
            not (row.get("raw_status") or "").startswith("integer optimal") or
            row.get("feasibility_status") != "FEASIBLE_EXACT_POLICY" or
            not row.get("policy_sha256") or not row.get("source_sha256")):
        return False
    ref = references.get(row.get("instance_sha256"))
    if ref is None or not ref.get("source_sha256"):
        return False
    try:
        value = exact(row)
        lower, upper, physical = (float(row[k]) for k in
                                  ("lower_bound", "upper_bound", "physical_value"))
        width = upper - lower
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False
    if not (value is not None and value == exact(ref) and
            math.isfinite(width) and lower == physical and
            0 <= width <= MILP_OBJECTIVE_ATOL):
        return False
    row.update(original_validation_status=row["status"],
               original_validation_reason=row["termination_reason"],
               status="OPTIMAL", termination_reason="OPTIMAL_REVALIDATED",
               physical_certified_optimal=True,
               certificate_basis="INDEPENDENT_EXACT_CIR_REFERENCE_MATCH",
               revalidation_reference_sha256=ref["source_sha256"],
               revalidation_bound_difference=width)
    return True


def capped_time(row):
    """Observed certified solve time or the declared censoring limit for a timeout."""
    if certified(row) and row.get("elapsed_seconds") not in (None, ""):
        return float(row["elapsed_seconds"])
    if row["status"] == "TIME_LIMIT":
        limit = float(row["time_limit_seconds"])
        require(math.isfinite(limit) and limit > 0, "Invalid time limit")
        return limit
    return None


MEMORY_STATUSES = {"MEMORY_LIMIT", "GLOBAL_MEMORY_LIMIT", "OUT_OF_MEMORY", "JOB_MEMORY_LIMIT"}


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
        capped = [t for r in group if (t := capped_time(r)) is not None]
        gaps = numbers(group, "relative_gap")
        nodes = [float(v) for r in complete for v in [r.get("search_nodes") if r.get("search_nodes")
                 not in (None, "") else r.get("milp_nodes")] if v not in (None, "")]
        ratios = []
        for r in complete:
            ref = references.get((compatible_key(r), r["instance_sha256"]))
            if ref and r.get("elapsed_seconds") and float(r["elapsed_seconds"]) > 0 and exact(r) == exact(ref):
                ratios.append(float(ref["elapsed_seconds"]) / float(r["elapsed_seconds"]))
        yield dict(zip(GROUP, key), planned=len(group), observed=len(group)-stat["MISSING_RECORD"]-stat["PENDING"],
                   attempted=sum(yes(r.get("attempted")) for r in group), physical_optimal=len(complete),
                   physical_feasible=sum(r.get("feasibility_status")=="FEASIBLE_EXACT_POLICY" for r in group),
                   nominal_only_optimal=sum(yes(r.get("nominal_model_only")) and r["status"]=="OPTIMAL" for r in group),
                   timeouts=stat["TIME_LIMIT"], errors=stat["ERROR"], missing=stat["MISSING_RECORD"],
                   pending=stat["PENDING"],
                   status_counts=json.dumps(dict(sorted(stat.items())),sort_keys=True),
                   timed_optima=len(times), mean_seconds=statistics.mean(times) if times else None,
                   median_seconds=statistics.median(times) if times else None, gap_count=len(gaps),
                   mean_relative_gap=statistics.mean(gaps) if gaps else None, node_count=len(nodes),
                   mean_nodes=statistics.mean(nodes) if nodes else None, speedup_pairs=len(ratios),
                   median_speedup_vs_rdp_default=statistics.median(ratios) if ratios else None,
                   timed_optima_or_timeouts=len(capped),
                   capped_mean_seconds=statistics.mean(capped) if capped else None,
                   capped_median_seconds=statistics.median(capped) if capped else None)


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
            timed = [(r, t) for r in subset if (t := capped_time(r)) is not None]
            require(len({r["instance_sha256"] for r, _ in timed}) == len(timed),
                    "Competing timings for one planned instance")
            times = [t for _, t in timed]
            ml = len({r["instance_sha256"] for r in subset if r["status"] in MEMORY_STATUSES})
            errors = len({r["instance_sha256"] for r in subset if r["status"] == "ERROR"})
            pending = {r["instance_sha256"] for r in subset if r["status"] == "PENDING"}
            terminal = {r["instance_sha256"] for r in subset if r["status"] not in ("PENDING", "MISSING_RECORD")}
            remaining = len(pending-terminal)
            if not times and not ml and not errors and not remaining:
                cells.append("—")
                continue
            time = f"{statistics.mean(times):.3f}" if times else "—"
            suffix = (f"; {ml} ML" if ml else "") + (f"; {errors} E" if errors else "")
            suffix += f"; {remaining} pend." if remaining else ""
            cells.append(f"{time} ({len(optimal)}/{len(planned)}){suffix}")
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
    incoming=defaultdict(list)
    for problem,family,row in active_results():
        incoming[problem,family].append(row)
    tables = {}
    exports = []
    for problem in (EX, SEQ):
        for family in CASES:
            folder = ROOT / "problems" / problem / "results" / family
            detail = folder / "results_by_instance.csv"
            rows=read_csv(detail)
            if args.from_archive:
                records = [r for r in ex if r["family"] == family] if problem == EX else list(sequential(family))
                fresh=[r for r in records if active_method(problem,r)]
                active_prefixes=tuple(study[0]+"/" for study in STUDIES.values())
                rows=fresh+[r for r in rows if r["campaign"].startswith(active_prefixes)]
            if incoming[problem,family]:
                rows=merge_results(rows,incoming[problem,family])
            revalidated = sum(revalidate_objective(r) for r in rows)
            if problem == SEQ:
                references = {r["instance_sha256"]: r for r in rows
                              if r["method"] == "cir" and certified(r) and exact(r) is not None}
                revalidated += sum(revalidate_sequential_objective(r, references) for r in rows)
            require(all(active_method(problem, r) for r in rows), f"Archived method in {detail}")
            tables[problem, family] = main_table(problem, family, rows)
            exports.append((folder,rows,list(summary(rows)),revalidated))
            print(problem, family, len(rows), sum(certified(r) for r in rows))
    for folder,rows,aggregated,revalidated in exports:
        if args.from_archive or revalidated or incoming[folder.parents[1].name,folder.name]:
            write_csv(folder/"results_by_instance.csv",rows)
        write_csv(folder/"summary.csv",aggregated)

    publish_tables(tables)

if __name__ == "__main__":
    main()
