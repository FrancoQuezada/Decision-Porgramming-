"""Prepare, inspect, and explicitly run the four approved Oil campaigns."""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
import sys
import time

from protocol import digest, signature
from run import (ROOT, PROBLEMS, configuration, jobs_for, launch, load_plan,
                 prepare, repo_state, validate_inputs)
from scheduler import atomic_json, monitoring_status, read_results, read_toml, scheduler_lock
sys.path.insert(0, str(ROOT/"scripts"))
from prepare_workspace import recover_original

RESULTS = ROOT/"experiments/results"
DEFAULT_ID = "pending-20261127-v1"
STUDIES = {
    1: ("sequential_original_cir", "sequential", "original", "cir", 1, 8),
    2: ("extended_informative_rjt", "ex-ante", "informative", "rjt", 1, 8),
    3: ("extended_original_rjt", "ex-ante", "original", "rjt", 1, 8),
    4: ("sequential_informative_cir_extension", "sequential", "informative", "cir", 6, 8),
}
INPUT_FIELDS = ("instance_id", "seed", "tests", "file_sha256", "method", "problem",
                "dataset", "solver_configuration", "job_id")


def csv_rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def exact_value(row):
    return Fraction((row["policy_value_exact"] or row["objective_exact"]).replace("//","/"))


def study_plan(number, config, *, recover=False):
    _, problem, family, method, low, high = STUDIES[number]
    folder = ROOT/"problems"/PROBLEMS[problem]
    catalog = folder/"instances"/family/"catalog.csv"
    entries = [r for r in csv_rows(catalog) if low<=int(r["tests"])<=high]
    if Counter(int(r["tests"]) for r in entries) != Counter({m:5 for m in range(low,high+1)}):
        raise ValueError(f"Expected five instances per size in {catalog}")
    if len({r["sha256"] for r in entries}) != len(entries):
        raise ValueError(f"Duplicate instance hash in {catalog}")
    if family=="original" and recover:
        for r in entries:
            recover_original(ROOT/r["historical_path"],r["sha256"])
    jobs = jobs_for(problem,family,[method],low,high,config)
    prior = defaultdict(list)
    for row in csv_rows(folder/"results"/family/"results_by_instance.csv"):
        prior[row["instance_id"]].append(row)
    for job in jobs:
        references=[]
        matching=prior[job["instance_id"]]
        previous_methods=set()
        for row in matching:
            if (row["instance_sha256"],int(row["seed"]),int(row["tests"])) != (
                job["file_sha256"],job["seed"],job["tests"]):
                raise ValueError("Previous experiment used a different instance: "+job["instance_id"])
            previous_methods.add(row["method"])
            if row["status"]!="OPTIMAL" or row["physical_certified_optimal"].lower()!="true":
                continue
            if row["method"] in (method,method.upper()):
                raise ValueError("Definitive result already exists: "+job["job_id"])
            if row["method"] in ("RDP Corrected","IRBB probing","rdp","rjt"):
                references.append((exact_value(row),row))
        expected = {"rdp","rjt"} if number==1 else {"RDP Corrected","IRBB probing"} if number in (2,3) else set()
        if not expected<=previous_methods:
            raise ValueError("Missing common-input evidence: "+job["instance_id"])
        if references:
            value=references[0][0]
            if any(v!=value for v,_ in references):
                raise ValueError("Certified values disagree: "+job["instance_id"])
            job["reference_exact"]=f"{value.numerator}//{value.denominator}"
            job["reference_sources"]=[dict(method=row["method"],sha256=row["source_sha256"],
                                           path=row["source_file"]) for _,row in references]
        if number in (2,3) and not references:
            raise ValueError("Ex-ante RJT has no exact reference: "+job["instance_id"])

    metadata=dict(study=number,catalog_sha256=digest(catalog),julia_version=read_toml(ROOT/"Manifest.toml")["julia_version"])
    if method=="rjt":
        metadata["cplex_version"]="22.1.1"
    if number==4:
        extended=catalog.with_name("extension_manifest.toml")
        manifest=read_toml(extended)
        if manifest["parent_manifest_sha256"]!=digest(catalog.with_name("manifest.toml")):
            raise ValueError("Parent informative manifest changed")
        frozen={r["id"]:(r["M"],r["seed"],r["file_sha256"]) for r in manifest["records"]}
        actual={j["instance_id"]:(j["tests"],j["seed"],j["file_sha256"]) for j in jobs}
        if frozen!=actual:
            raise ValueError("Extension catalog differs from its manifest")
        metadata["extension_manifest_sha256"]=digest(extended)
    return jobs,metadata


def reject_completed_elsewhere(output, jobs):
    wanted={(j["instance_hash"],j["method"]) for j in jobs}
    for other in output.parent.glob("*"):
        if other==output or not (other/"protocol.json").is_file():
            continue
        for row in read_results(other).values():
            if (row.get("instance_hash"),row.get("method")) in wanted and row.get("certified_optimal") is True:
                raise ValueError(f"Certified result in {other}: {row['job_id']}")


def preflight(protos):
    julia=protos[0]["julia"]
    for protocol in protos:
        if protocol["julia"]!=julia:
            raise ValueError("Plans use different Julia executables")
    version=subprocess.check_output([julia,"--version"],text=True).strip().split()[-1]
    if any(p["metadata"]["julia_version"]!=version for p in protos):
        raise ValueError(f"Unexpected Julia runtime {version}")
    if any("cplex_version" in p["metadata"] for p in protos):
        # Opening the optimizer checks the native library and license without optimize!.
        program='using CPLEX; import MathOptInterface as MOI; println(MOI.get(CPLEX.Optimizer(), MOI.SolverVersion()))'
        cplex=subprocess.check_output([julia,"--project=environments/cplex","--startup-file=no",
                                      "--threads=1","-e",program],cwd=ROOT,text=True).strip().splitlines()[-1]
        if any(p["metadata"].get("cplex_version",cplex)!=cplex for p in protos):
            raise ValueError(f"Unexpected native CPLEX version: {cplex}")


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("prepare","status","run","resume"))
    parser.add_argument("study",choices=("all","1","2","3","4"))
    parser.add_argument("--id",default=DEFAULT_ID)
    parser.add_argument("--retry-failed",action="store_true")
    options={"workers":int,"small-workers":int,"medium-workers":int,"large-workers":int,
             "global-gib":float,"job-gib":float,"system-gib":float}
    for name,kind in options.items():
        parser.add_argument("--"+name,type=kind)
    args=parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*",args.id):
        parser.error("Invalid campaign identifier")
    if args.retry_failed and args.command!="resume":
        parser.error("--retry-failed requires resume")
    overrides={k.replace("-","_"):getattr(args,k.replace("-","_")) for k in options}
    overrides={k.removesuffix("_workers") if k!="workers" else k:v for k,v in overrides.items() if v is not None}
    if overrides and args.command!="prepare":
        parser.error("Resource limits can only be set when preparing a new plan")
    numbers=list(STUDIES) if args.study=="all" else [int(args.study)]
    outputs=[RESULTS/STUDIES[n][0]/args.id for n in numbers]
    if args.command=="prepare":
        config=configuration(**overrides)
        plans=[]
        for n,out in zip(numbers,outputs):
            if out.exists():
                protocol=load_plan(out)
                if protocol["config"]!=config or protocol["metadata"]["study"]!=n:
                    raise ValueError(f"Existing plan differs: {out}. Choose a new identifier.")
                validate_inputs(protocol)
                plans.append((protocol["jobs"],protocol["metadata"]))
            else:
                plans.append(study_plan(n,config,recover=True))
        for out,(jobs,metadata) in zip(outputs,plans):
            reject_completed_elsewhere(out,jobs)
            prepare(out,config,jobs,metadata)
        return 0
    if args.command=="status":
        for out in outputs:
            protocol=load_plan(out,verify_sources=False)
            print(json.dumps(monitoring_status(protocol["jobs"],out),indent=2))
        return 0
    with scheduler_lock() as lock:
        protocols=[load_plan(out) for out in outputs]
        for out,protocol in zip(outputs,protocols):
            validate_inputs(protocol)
            reject_completed_elsewhere(out,protocol["jobs"])
        preflight(protocols)
        for out,protocol in zip(outputs,protocols):
            print(f"Active campaign: {out.relative_to(ROOT)}",flush=True)
            env=dict(repo_state(),protocol_sha256=signature(protocol))
            session=str(time.time_ns())
            atomic_json(out/"sessions"/f"{session}.json",env)
            code=launch(out,protocol,retry_failed=args.retry_failed,lock=lock,session=session)
            if code:
                return code
    return 0


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (ValueError, FileNotFoundError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(exc,file=sys.stderr)
        raise SystemExit(1)
