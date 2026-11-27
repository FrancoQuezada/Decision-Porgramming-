"""Prepare and explicitly run an Oil campaign using a frozen input catalog."""
import argparse
import csv
import json
import math
import os
import platform
from pathlib import Path
import subprocess

from protocol import digest, fingerprint
from scheduler import ROOT, GIB, atomic_json, execute_campaign, job_states

PROBLEMS = {"ex-ante": "oil_wildcatter", "sequential": "sequential_oil_wildcatter"}
METHODS = {"ex-ante": ("rdp", "rjt", "irbb"), "sequential": ("rdp", "rjt", "cir")}
WORKER = Path(__file__).with_name("worker.jl")
SOLVER_CONFIG = ROOT / "environments/cplex/campaign.toml"


def configuration(seconds, workers):
    return dict(hardware=dict(global_experiment_ram_gib=24, reserved_system_ram_gib=3,
                              max_concurrent_jobs=workers),
                parallelism=dict(small_max_jobs=workers, medium_max_jobs=workers, large_max_jobs=workers),
                memory_reservations=dict(calibrated_min_gib=1),
                memory_estimates=dict(rss_growth_margin_gib=.125),
                execution=dict(poll_seconds=.25, tree_scan_seconds=.5, queue_notice_seconds=30,
                               idle_timeout_seconds=60, target_concurrent_jobs=workers),
                limits=dict(time_seconds=seconds, per_job_memory_gib=16, initialization_seconds=600,
                            validation_seconds=300, termination_grace_seconds=3),
                tolerances=dict(absolute=1e-7, relative=1e-9))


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
            # Use conservative scheduling estimates. The worker enforces the active formulation.
            if method == "rdp":
                y = 2 * 8 ** size
                memory = math.ceil(1.5 * (GIB + 768*y + 32*(size+2)*y + 64*y))
            else:
                memory = GIB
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
    return jobs


def command_for_job(julia, job, folder):
    project = ROOT if job["solver_configuration"] == "none" else SOLVER_CONFIG.parent
    return [julia, f"--project={project}", "--startup-file=no", "--history-file=no",
            "--threads=1", "--gcthreads=1,0", str(WORKER), str(ROOT / job["instance"]),
            job["file_sha256"], job["problem"], job["method"], str(job["time_seconds"]),
            str(folder), str(SOLVER_CONFIG)]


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
        protocol = fingerprint(ROOT, config, jobs)
        output.mkdir(parents=True, exist_ok=False)
        atomic_json(output / "protocol.json", protocol)
        proc = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True, capture_output=True)
        atomic_json(output / "environment.json",
                    dict(code_commit=proc.stdout.strip() or None, platform=platform.platform(),
                         logical_cpus=os.cpu_count()))
        print(f"Prepared {len(jobs)} jobs")
        return
    protocol = json.loads((output / "protocol.json").read_text())
    config, jobs = protocol["config"], protocol["jobs"]
    if protocol != fingerprint(ROOT, config, jobs):
        raise ValueError("Campaign protocol changed. Use a new output directory.")
    if args.command == "status":
        print(json.dumps(job_states(jobs, output), indent=2))
        return
    for job in jobs:
        if digest(ROOT / job["instance"]) != job["file_sha256"]:
            raise ValueError("Instance checksum mismatch: " + job["instance"])
    if any(job["problem"] == "ex-ante" and job["method"] == "rdp" for job in jobs):
        if not (ROOT / "external/Decision-Programming-new-formulation/oil/test_oil_DP.jl").is_file():
            raise FileNotFoundError("Ex-ante RDP requires scripts/setup_external.jl")
    return execute_campaign(jobs, config, output, protocol,
                            lambda job, folder: command_for_job(protocol["julia"], job, folder))


if __name__ == "__main__":
    raise SystemExit(main())
