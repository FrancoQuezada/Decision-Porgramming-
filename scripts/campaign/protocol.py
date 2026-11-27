"""Bind a new campaign to its exact inputs, methods, configuration and sources."""
import hashlib
import json
import os
import shutil
from pathlib import Path

SCHEMA = "oil-active-v1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(root, config, jobs):
    files = {root / n for n in ("Project.toml", "Manifest.toml", "external.lock.toml")}
    files.update((root / "src").rglob("*.jl"))
    files.update((root / "problems").glob("*/code/**/*.jl"))
    files.update(p for p in Path(__file__).parent.iterdir() if p.suffix in {".py", ".jl"})
    if any(job["solver_configuration"] != "none" for job in jobs):
        files.update((root / "environments/cplex").glob("*.toml"))
    julia = shutil.which(os.environ.get("DP_BENCHMARK_JULIA", "julia"))
    if julia is None:
        raise FileNotFoundError("Julia executable")
    return dict(schema=SCHEMA, config=config, jobs=jobs, julia=julia,
                source_hashes={str(p.relative_to(root)): digest(p) for p in sorted(files)})


def authorize_execution(output, current, write):
    path = output / "protocol.json"
    if current.get("schema") != SCHEMA:
        raise ValueError("Unrecognized campaign protocol")
    if path.exists():
        if json.loads(path.read_text()) != current:
            raise ValueError("Campaign protocol changed. Use a new output directory.")
    else:
        if (output / "jobs").exists() or (output / "attempts").exists():
            raise ValueError("Prior results without an active protocol are immutable")
        write(path, current)
    signature = hashlib.sha256(json.dumps(current, sort_keys=True).encode()).hexdigest()
    return dict(scientific_protocol_sha256=signature, operational_epoch=signature)
