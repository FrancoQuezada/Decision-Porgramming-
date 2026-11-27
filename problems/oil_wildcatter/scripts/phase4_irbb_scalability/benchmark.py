"""Larger standard informative inputs; reuse the existing IRBB campaign machinery.

Importing this file performs no generation, warm-up, optimization or writes.
"""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'problems/oil_wildcatter/scripts/phase4_extended'))
import benchmark as previous
from report import summarize

CONFIG = ROOT / 'experiments/phase4_irbb_scalability/config.toml'
DRIVER = Path(__file__).resolve().with_suffix('.jl')


def main():
    extension = previous.read_toml(CONFIG)
    c = previous.load_config(ROOT / extension['base_config'])
    sizes = extension['sizes']
    e = c['experiments']
    if e['informative_profile'] != 'standard':
        raise ValueError('Expected the existing standard informative profile')
    selection = dict(sizes=sizes, informative_seeds=e['informative_seeds'], informative_profile='standard')
    e['min_tests'], e['max_tests'] = min(sizes), max(sizes)
    floors = c['memory_reservations']['irbb_gib_by_tests']
    floors.extend([floors[-1]] * (max(sizes) - len(floors)))
    data = ROOT / extension['input_directory']
    c['execution']['manifest'] = str((data / 'manifest.json').relative_to(ROOT))
    c['execution']['output_directory'] = extension['output_directory']
    manifest_path = ROOT / c['execution']['manifest']

    if not manifest_path.exists():
        subprocess.run([os.environ.get('DP_BENCHMARK_JULIA', 'julia'), '--project=' + str(ROOT),
                        '--startup-file=no', '--history-file=no', '--threads=1', '--gcthreads=1,0',
                        str(DRIVER), '--generate'], cwd=ROOT, check=True,
                       env=dict(os.environ, **previous.THREAD_ENV))
        with (data / 'cases.csv').open() as f:
            cases = list(csv.DictReader(f))
        instances = [dict(instance_id=r['id'], dataset='informative', profile=r['profile'],
                          seed=int(r['seed']), seed_index=int(r['seed_index']), tests=int(r['tests']),
                          states=int(r['states']), reports=int(r['reports']), instance=r['instance'],
                          instance_hash=r['instance_hash'], file_sha256=previous.digest(ROOT / r['instance']),
                          raw_snapshot='', raw_hash='') for r in cases]
        manifest = dict(schema='phase4-extended-inputs-v1', instances_per_size=e['instances_per_size'],
                        selection=selection, source_cases_sha256=previous.digest(data / 'cases.csv'),
                        instances=instances)
        previous.atomic_json(manifest_path, manifest)
    manifest = json.loads(manifest_path.read_text())
    expected = {(m, seed) for m in sizes for seed in e['informative_seeds']}
    actual = [(r['tests'], r['seed']) for r in manifest['instances']]
    if (manifest['selection'] != selection or len(actual) != len(expected) or set(actual) != expected):
        raise ValueError('Saved input selection differs from this campaign configuration')
    previous.campaign_protocol.validate_inputs(ROOT, manifest)

    jobs = []
    for instance in manifest['instances']:
        job = dict(instance, algorithm='irbb', solver_configuration='none',
                   job_id=f"{instance['instance_id']}__irbb__none", tier=previous.tier_of(instance['tests']))
        job.update(previous.reservation_details(job, c))
        jobs.append(job)
    jobs.sort(key=lambda j: (j['tests'], j['seed_index']))

    protocol = previous.fingerprint(c, manifest)
    # Capture the new selection/worker adapter as scientific provenance too.
    for path in (CONFIG, Path(__file__).resolve(), DRIVER, ROOT / 'problems/oil_wildcatter/scripts/phase4/generate.jl'):
        protocol['scientific']['source_hashes'][str(path.relative_to(ROOT))] = previous.digest(path)
    protocol['scientific_sha256'] = previous.campaign_protocol.object_hash(protocol['scientific'])

    original_command = previous.command_for_job

    def worker_command(job, config, folder, root):
        command = original_command(job, config, folder, root)
        index = command.index(str(root / 'problems/oil_wildcatter/scripts/phase4_extended/worker.jl'))
        command[index:index+1] = [str(DRIVER), '--worker']
        return command

    # Retain the production scheduler path, environment record and all RSS/timing controls.
    previous.command_for_job = worker_command
    output = ROOT / c['execution']['output_directory']
    print(f'{len(jobs)} IRBB jobs; M={sizes}; seeds={e["informative_seeds"]}', flush=True)
    code = previous.execute_campaign(jobs, c, output, protocol)
    summarize(jobs, c, output)
    return code


if __name__ == '__main__':
    sys.exit(main())
