"""Prepare and explicitly run an Oil campaign using a frozen input catalog."""
import argparse
import csv
import json
import math
import os
import platform
from pathlib import Path
import subprocess
import tempfile

from protocol import digest, fingerprint, signature
from scheduler import ROOT, GIB, atomic_json, execute_campaign, monitoring_status

PROBLEMS = {"ex-ante": "oil_wildcatter", "sequential": "sequential_oil_wildcatter"}
METHODS = {"ex-ante": ("rdp", "rjt", "irbb"), "sequential": ("rdp", "rjt", "cir")}
WORKER = Path(__file__).with_name("worker.jl")
SOLVER_CONFIG = ROOT / "environments/cplex/campaign.toml"


# Ex-ante RJT dimensions counted from the pinned junction tree and factor scopes.
RJT_DIMENSIONS = ((179,221),(781,956),(3183,3887),(12785,15602),(51187,62453),
                  (204789,249848),(819191,999419),(3276793,3997694))
CIR_RESERVATION_GIB = (1.5,1.5,1.5,2,2.5,3,4.5,7)


def memory_estimate(problem, method, size):
    if method == "rjt" and problem == "ex-ante" and 1 <= size <= 8:
        variables, constraints = RJT_DIMENSIONS[size-1]
        return math.ceil(4*(1.5 + 2048*(variables+constraints)/GIB))*GIB//4
    if method == "cir" and 1 <= size <= 8:
        return round(CIR_RESERVATION_GIB[size-1]*GIB)
    if method == "rdp":
        y = 2*8**size
        return math.ceil(1.5*(GIB + 768*y + 32*(size+2)*y + 64*y))
    return GIB


def configuration(seconds=3600, workers=12, *, small=12, medium=8, large=4,
                  global_gib=24, job_gib=16, system_gib=3):
    if min(workers, small, medium, large) < 1 or max(workers, small, medium, large)>12:
        raise ValueError("Worker caps must be within 1–12")
    if any(not math.isfinite(x) or x<=0 for x in (seconds,global_gib,job_gib,system_gib)):
        raise ValueError("Time and memory budgets must be positive finite numbers")
    return dict(hardware=dict(global_experiment_ram_gib=global_gib, reserved_system_ram_gib=system_gib,
                              max_concurrent_jobs=workers),
                parallelism=dict(small_max_jobs=min(small,workers), medium_max_jobs=min(medium,workers),
                                 large_max_jobs=min(large,workers)),
                memory_reservations=dict(calibrated_min_gib=1),
                memory_estimates=dict(rss_growth_margin_gib=.125),
                execution=dict(poll_seconds=.25, tree_scan_seconds=.5, queue_notice_seconds=30,
                               idle_timeout_seconds=60, target_concurrent_jobs=workers),
                limits=dict(time_seconds=seconds, per_job_memory_gib=job_gib, initialization_seconds=600,
                            validation_seconds=300, termination_grace_seconds=3),
                tolerances=dict(absolute=1e-7, relative=1e-9,
                                objective_absolute=0.1, objective_relative=0.0))


def jobs_for(problem, family, methods, min_m, max_m, config):
    folder = ROOT / "problems" / PROBLEMS[problem] / "instances" / family
    with (folder / "catalog.csv").open(newline="") as file:
        rows = list(csv.DictReader(file))
    jobs = []
    for row in rows:
        size = int(row["tests"])
        if not min_m <= size <= max_m:
            continue
        path = ROOT / row["historical_path"] if family == "original" else folder / (row["instance_id"] + ".toml")
        if not path.is_file():
            raise FileNotFoundError(f"Recover the {problem} {family} catalog input: {path}")
        if digest(path) != row["sha256"]:
            raise ValueError(f"Catalog checksum mismatch: {path}")
        for method in methods:
            memory = memory_estimate(problem, method, size)
            jobs.append(dict(instance=str(path.relative_to(ROOT)), instance_id=row["instance_id"],
                             file_sha256=row["sha256"], instance_hash=row["sha256"], seed=int(row["seed"]),
                             tests=size, dataset=family, problem=problem, method=method, algorithm=method,
                             solver_configuration="CPLEX-Default" if method in ("rdp", "rjt") else "none",
                             job_id=f"{row['instance_id']}__{method}",
                             tier="small" if size <= 3 else "medium" if size == 4 else "large",
                             reservation_bytes=memory, estimated_memory_bytes=memory,
                             time_seconds=config["limits"]["time_seconds"]))
    if not jobs or len({j["job_id"] for j in jobs}) != len(jobs):
        raise ValueError("Campaign requires a nonempty catalog selection with unique jobs")
    return sorted(jobs,key=lambda j:(j["tests"],j["instance_id"],j["method"]))


def command_for_job(julia, job, folder):
    project = ROOT if job["solver_configuration"] == "none" else SOLVER_CONFIG.parent
    return [julia, f"--project={project}", "--startup-file=no", "--history-file=no",
            "--threads=1", "--gcthreads=1,0", str(WORKER), str(ROOT / job["instance"]),
            job["file_sha256"], job["problem"], job["method"], str(job["time_seconds"]),
            str(folder), str(SOLVER_CONFIG), job.get("reference_exact", "")]


def repo_state():
    def git(*args):
        proc = subprocess.run(["git","-C",str(ROOT),*args], text=True, capture_output=True)
        return proc.stdout.strip() if proc.returncode == 0 else None
    return dict(code_commit=git("rev-parse","HEAD"), working_tree_status=git("status","--porcelain"),
                platform=platform.platform(), logical_cpus=len(os.sched_getaffinity(0)), python=platform.python_version())


def prepare(output, config, jobs, metadata=None):
    protocol = fingerprint(ROOT, config, jobs, metadata=metadata)
    if output.exists():
        if json.loads((output/"protocol.json").read_text()) != protocol:
            raise ValueError(f"Existing plan differs: {output}. Choose a new identifier.")
        load_plan(output)
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output.parent, prefix=".preparing-") as work:
            staged=Path(work)/"plan"
            atomic_json(staged/"environment.json", repo_state())
            atomic_json(staged/"protocol.sha256.json", {"sha256": signature(protocol)})
            atomic_json(staged/"protocol.json", protocol)
            staged.rename(output)
    print(f"{output.relative_to(ROOT)}: {len(jobs)} jobs")


def load_plan(output, verify_sources=True):
    protocol = json.loads((output/"protocol.json").read_text())
    if json.loads((output/"protocol.sha256.json").read_text())["sha256"] != signature(protocol):
        raise ValueError(f"Plan checksum changed: {output}")
    if verify_sources and protocol != fingerprint(ROOT, protocol["config"], protocol["jobs"],
                                                   metadata=protocol.get("metadata")):
        raise ValueError(f"Campaign protocol changed: {output}. Use a new output directory.")
    return protocol


def validate_inputs(protocol):
    for job in protocol["jobs"]:
        if digest(ROOT/job["instance"]) != job["file_sha256"]:
            raise ValueError("Instance checksum mismatch: "+job["instance"])


def launch(output, protocol, *, retry_failed=False, lock=None, session=None):
    validate_inputs(protocol)
    if any(j["problem"]=="ex-ante" and j["method"]=="rdp" for j in protocol["jobs"]):
        if not (ROOT/"external/Decision-Programming-new-formulation/oil/test_oil_DP.jl").is_file():
            raise FileNotFoundError("Ex-ante RDP requires scripts/setup_external.jl")
    return execute_campaign(protocol["jobs"], protocol["config"], output, protocol,
                            lambda job, folder: command_for_job(protocol["julia"],job,folder),
                            retry_failed=retry_failed,lock=lock,session=session)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "run", "resume", "status"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--problem", choices=PROBLEMS, default="sequential")
    parser.add_argument("--family", choices=("original", "informative"), default="informative")
    parser.add_argument("--methods", nargs="+", choices=("rdp", "rjt", "irbb", "cir"))
    parser.add_argument("--min-m", type=int, default=1)
    parser.add_argument("--max-m", type=int, default=8)
    parser.add_argument("--seconds", type=float, default=3600)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--retry-failed", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / "experiments/results") or output == ROOT / "experiments/results":
        parser.error("output must be a campaign directory under experiments/results")
    if args.command == "prepare":
        methods = args.methods or METHODS[args.problem]
        if set(methods) - set(METHODS[args.problem]):
            parser.error("method is unavailable for this problem")
        if not 1 <= args.workers <= 12 or not math.isfinite(args.seconds) or args.seconds <= 0:
            parser.error("choose 1–12 workers and a finite positive time limit")
        config = configuration(args.seconds, args.workers)
        jobs = jobs_for(args.problem, args.family, methods, args.min_m, args.max_m, config)
        prepare(output, config, jobs)
        return
    protocol = load_plan(output, verify_sources=args.command!="status")
    if args.command == "status":
        print(json.dumps(monitoring_status(protocol["jobs"],output),indent=2))
        return
    return launch(output, protocol, retry_failed=args.retry_failed)


if __name__ == "__main__":
    raise SystemExit(main())
