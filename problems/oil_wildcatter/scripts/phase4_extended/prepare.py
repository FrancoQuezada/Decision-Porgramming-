"""Select frozen Phase-4 inputs; no optimization imports or generator execution."""
import csv
import hashlib
import json
import tarfile
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def select_inputs(root, config, restore=False):
    e = config['experiments']
    if e['instances_per_size'] != 5:
        raise ValueError('This protocol requires exactly five instances per size')
    indices, seeds = e['original_seed_indices'], e['informative_seeds']
    if len(set(indices)) != 5 or len(set(seeds)) != 5:
        raise ValueError('Five distinct original indices and informative seeds required')
    if e['informative_profile'] != 'standard':
        raise ValueError('The primary informative campaign uses only standard')
    with (root / 'experiments/phase4/cases.csv').open() as f:
        cases = list(csv.DictReader(f))
    chosen = []
    for dataset in ('original', 'informative'):
        for m in range(e['min_tests'], e['max_tests'] + 1):
            rows = [r for r in cases if int(r['tests']) == m and
                    ((dataset == 'original' and r['campaign'] == 'A' and
                      int(r['seed_index']) in indices) or
                     (dataset == 'informative' and r['campaign'] == 'B' and
                      r['profile'] == 'standard' and int(r['seed']) in seeds))]
            rows.sort(key=lambda r: int(r['seed_index']))
            if len(rows) != 5:
                raise ValueError(f'Frozen inputs missing for {dataset}, M={m}')
            for r in rows:
                chosen.append(dict(instance_id=r['id'], dataset=dataset,
                                   profile=r['profile'], seed=int(r['seed']),
                                   seed_index=int(r['seed_index']), tests=m,
                                   states=int(r['states']), reports=int(r['reports']),
                                   instance=r['instance'], instance_hash=r['instance_hash'],
                                   raw_snapshot=r['raw_snapshot'], raw_hash=r['raw_hash']))
    archive = root / 'experiments/phase4/inputs.tar.gz'
    needed = {r[k] for r in chosen for k in ('instance', 'raw_snapshot') if r[k]}
    if restore:
        # Copy only explicitly selected members; never overwrite existing inputs.
        with tarfile.open(archive) as tar:
            for name in sorted(needed):
                target = root / name
                if target.exists():
                    continue
                member = tar.getmember(name)
                if not member.isfile() or not target.resolve().is_relative_to(root.resolve()):
                    raise ValueError(f'Unsafe archive member {name}')
                target.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as source, target.open('xb') as dest:
                    dest.write(source.read())
    # Hash the archive member even if the ignored extracted directory is absent.
    with tarfile.open(archive) as tar:
        for r in chosen:
            for key in ('instance', 'raw_snapshot'):
                name = r[key]
                if not name:
                    continue
                content = tar.extractfile(name).read()
                h = hashlib.sha256(content).hexdigest()
                if (root / name).exists() and digest(root / name) != h:
                    raise ValueError(f'Frozen input differs from archive: {name}')
                if key == 'instance':
                    r['file_sha256'] = h
                elif h != r['raw_hash']:
                    raise ValueError(f'Raw hash mismatch: {name}')
    return dict(schema='phase4-extended-inputs-v1', instances_per_size=5,
                selection=dict(original_seed_indices=indices, informative_seeds=seeds, informative_profile='standard'),
                source_cases_sha256=digest(root / 'experiments/phase4/cases.csv'),
                archive_sha256=digest(archive), instances=chosen)


def prepare(root, config):
    payload = select_inputs(root, config, restore=True)
    path = root / config['execution']['manifest']
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + '\n')
    for dataset in ('original', 'informative'):
        rows = [r for r in payload['instances'] if r['dataset'] == dataset]
        with (path.parent / f'{dataset}.csv').open('w') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    return payload
