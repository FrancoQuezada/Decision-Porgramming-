#!/usr/bin/env python3
"""Deterministic compact archives of all snapshots and per-run policy charts."""
import gzip,tarfile,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
def archive(destination,files):
    with destination.open('wb') as raw:
        with gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) as compressed:
            with tarfile.open(fileobj=compressed,mode='w|') as tar:
                for path in sorted(files):
                    info=tar.gettarinfo(str(path),arcname=str(path.relative_to(ROOT)))
                    info.mtime=0;info.uid=info.gid=0;info.uname=info.gname='';info.mode=0o644
                    with path.open('rb') as f:tar.addfile(info,f)
    return dict(sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),files=len(files),bytes=destination.stat().st_size)
(ROOT/'experiments/results/phase4').mkdir(parents=True, exist_ok=True)
manifest={}
for dest,folders in [('experiments/phase4/inputs.tar.gz',['experiments/phase4/instances','experiments/phase4/original_raw']),
        ('experiments/results/phase4/raw_runs.tar.gz',['experiments/results/phase4/runs'])]:
    files=[p for folder in folders for p in (ROOT/folder).glob('*.toml')]
    if files:manifest[dest]=archive(ROOT/dest,files)
(ROOT/'experiments/results/phase4/archive_manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(manifest,indent=2))
