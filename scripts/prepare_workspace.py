"""Populate the ignored campaign workspace from the public configurations and inputs."""
import csv
import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "problems/oil_wildcatter"
SEQ = ROOT / "problems/sequential_oil_wildcatter"


def install(src, dest):
    if dest.exists():
        if src.read_bytes() != dest.read_bytes():
            raise ValueError(f"Existing file differs: {dest}")
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)


def recover_original(path, expected):
    """Use the frozen archive only if the catalog's working copy is absent."""
    if not path.exists():
        source = ROOT / "local_archive" / path.relative_to(ROOT)
        if not source.is_file():
            raise FileNotFoundError(f"Recover the original instance from its pinned source: {path}")
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Archived instance checksum mismatch: {source}")
        install(source, path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Working instance checksum mismatch: {path}")



def main():
    install(ROOT / "problems/maintenance/scripts/config/phase3.toml", ROOT / "experiments/configurations/phase3.toml")
    for problem in (EX, SEQ):
        folder = problem / "instances/informative"
        with (folder / "catalog.csv").open(newline="") as f:
            for row in csv.DictReader(f):
                src = folder / (row["instance_id"] + ".toml")
                if hashlib.sha256(src.read_bytes()).hexdigest() != row["sha256"]:
                    raise ValueError(f"Published input differs: {src}")
                install(src, ROOT / row["historical_path"])
    install(SEQ / "instances/informative/manifest.toml", ROOT / "experiments/results/sequential_informative_2026_11/manifest.toml")
    install(SEQ / "instances/informative/extension_manifest.toml",
            ROOT / "experiments/instances/sequential_informative_extension/manifest.toml")


if __name__ == "__main__":
    main()
