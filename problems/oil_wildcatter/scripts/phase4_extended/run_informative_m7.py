"""Run only the five frozen informative M=7 Corrected / CPLEX-Default jobs.

Explicit execution only: imports never create directories, delegate cgroups,
start Julia, warm up a solver, or run optimization. Each invocation creates a
new results directory; earlier campaigns are never resumed or rewritten.
"""
import argparse
import contextlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

import benchmark as previous

ROOT = previous.ROOT
CONFIG = ROOT / 'experiments/phase4_extended/informative_m7_corrected_default.toml'
GIB = previous.GIB


class JobMemoryFence:
    def __init__(self, path, limit):
        self.path = path
        self.limit = limit
        path.mkdir()
        (path / 'memory.max').write_text(str(limit))
        (path / 'memory.swap.max').write_text('0')
        (path / 'memory.oom.group').write_text('1')

    def attach(self):
        # Called in the child before exec: Julia and all descendants start
        # inside the fence, including imports, warm-up and policy recovery.
        (self.path / 'cgroup.procs').write_text(str(os.getpid()))

    def stop(self):
        (self.path / 'cgroup.kill').write_text('1')

    def snapshot(self):
        events = dict((key, int(value)) for key, value in
                      (line.split() for line in (self.path / 'memory.events').read_text().splitlines()))
        return dict(memory_enforcement='cgroup_v2', memory_limit_bytes=self.limit,
                    cgroup_memory_peak_bytes=int((self.path / 'memory.peak').read_text()),
                    cgroup_memory_events=events, swap_limit_bytes=0)

    def close(self):
        # A killed descendant can still be exiting. The delegated scope also
        # owns cleanup when the launcher exits; never mask a saved outcome.
        with contextlib.suppress(OSError):
            self.path.rmdir()


class CampaignMemoryFence:
    def __init__(self, scope_unit, per_job, total):
        self.fences = []
        self.limit = per_job
        entry = next(line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines()
                     if line.startswith('0::'))
        scope = Path('/sys/fs/cgroup') / entry.lstrip('/')
        if scope.name != scope_unit or not scope_unit.startswith('dp-informative-m7-'):
            raise RuntimeError('Memory delegation must belong to this launcher scope')
        if 'memory' not in (scope / 'cgroup.controllers').read_text().split():
            raise RuntimeError('The systemd user scope has no delegated memory controller')
        # Keep the scope's processes in a leaf before enabling the controller.
        supervisor = scope / 'supervisor'
        supervisor.mkdir()
        for pid in (scope / 'cgroup.procs').read_text().split():
            (supervisor / 'cgroup.procs').write_text(pid)
        (scope / 'cgroup.subtree_control').write_text('+memory')
        self.workers = scope / 'workers'
        self.workers.mkdir()
        (self.workers / 'memory.max').write_text(str(total))
        (self.workers / 'memory.swap.max').write_text('0')
        (self.workers / 'cgroup.subtree_control').write_text('+memory')

    def new_job(self, job, folder):
        fence = JobMemoryFence(self.workers / (job['job_id'] + '-' + folder.name), self.limit)
        self.fences.append(fence)
        return fence

    def close(self):
        for fence in self.fences:
            if fence.path.exists():
                fence.stop()
                fence.close()
        with contextlib.suppress(OSError):
            self.workers.rmdir()


def campaign_configuration(path):
    dedicated = previous.read_toml(path)
    c = previous.load_config(ROOT / dedicated['base_config'])
    selection, resources = dedicated['selection'], dedicated['resources']
    expected = dict(dataset='informative', profile='standard', tests=7,
                    seeds=c['experiments']['informative_seeds'], algorithm='corrected',
                    solver_configuration='CPLEX-Default')
    if selection != expected or selection['seeds'] != [7, 19, 29, 41, 53]:
        raise ValueError('This launcher requires the five unchanged informative M=7 inputs')
    if resources != dict(max_concurrent_jobs=2, per_job_memory_gib=10,
                         global_experiment_ram_gib=20, threads_per_job=1,
                         time_seconds=3600, memory_enforcement='cgroup_v2'):
        raise ValueError('Expected two workers, 10/20 GiB, one thread and 3600 seconds')
    c['hardware'].update(max_concurrent_jobs=2, global_experiment_ram_gib=20, threads_per_job=1)
    c['parallelism'].update(small_max_jobs=2, medium_max_jobs=2, large_max_jobs=2)
    c['limits'].update(per_job_memory_gib=10, time_seconds=3600)
    c['execution']['target_concurrent_jobs'] = 2
    c['experiments'].update(min_tests=7, max_tests=7)
    for method in ('original', 'corrected', 'irbb'):
        key = method + '_gib_by_tests'
        c['memory_reservations'][key] = [min(v, 10) for v in c['memory_reservations'][key]]
    return dedicated, c


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--scope-unit', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    config_path = args.config.resolve()
    dedicated, c = campaign_configuration(config_path)
    if args.scope_unit is None:
        # A dedicated user scope delegates only this invocation. No sudo and no
        # persistent systemd configuration; failure never falls back to RSS-only.
        unit = 'dp-informative-m7-' + uuid.uuid4().hex + '.scope'
        command = ['systemd-run', '--user', '--scope', '--quiet', '--property=Delegate=yes',
                   '--unit=' + unit, sys.executable, str(Path(__file__).resolve()),
                   '--config', str(config_path), '--scope-unit', unit]
        return subprocess.run(command, cwd=ROOT, check=False).returncode

    source_path = ROOT / c['execution']['manifest']
    source = json.loads(source_path.read_text())
    instances = [i for i in source['instances'] if i['dataset'] == 'informative'
                 and i['profile'] == 'standard' and i['tests'] == 7]
    instances.sort(key=lambda i: i['seed_index'])
    if len(instances) != 5 or [i['seed'] for i in instances] != dedicated['selection']['seeds']:
        raise ValueError('The existing manifest does not contain exactly the five required inputs')
    # Reuse the existing frozen snapshots; no generation or archive restoration.
    for instance in instances:
        if previous.digest(ROOT / instance['instance']) != instance['file_sha256']:
            raise ValueError('Frozen input checksum differs: ' + instance['instance'])

    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    output = ROOT / dedicated['output_directory'] / (stamp + '-' + uuid.uuid4().hex[:12])
    if (ROOT / 'experiments/results/phase4_extended').resolve() in (output.resolve(), *output.resolve().parents):
        raise ValueError('This launcher must not write into the previous campaign')
    output.mkdir(parents=True, exist_ok=False)
    c['execution']['output_directory'] = str(output.relative_to(ROOT))
    c['execution']['manifest'] = str((output / 'manifest.json').relative_to(ROOT))
    manifest = dict(schema=source['schema'], instances_per_size=5,
                    selection=dedicated['selection'], source_manifest=str(source_path.relative_to(ROOT)),
                    source_manifest_sha256=previous.digest(source_path), instances=instances)
    previous.atomic_json(output / 'manifest.json', manifest)

    jobs = []
    for instance in instances:
        job = dict(instance, algorithm='corrected', solver_configuration='CPLEX-Default',
                   job_id=instance['instance_id'] + '__corrected__CPLEX-Default', tier='large')
        job.update(previous.model_estimate(instance, 'corrected', c))
        # An explicit capped run, not a claim that a 12 GiB fallback estimate
        # proves these inputs cannot run. The kernel enforces the requested cap.
        job.update(reservation_bytes=10 * GIB, reservation_source='explicit_cgroup_limit')
        jobs.append(job)

    protocol = previous.fingerprint(c, manifest)
    for path in (config_path, Path(__file__).resolve()):
        protocol['scientific']['source_hashes'][str(path.relative_to(ROOT))] = previous.digest(path)
    protocol['scientific_sha256'] = previous.campaign_protocol.object_hash(protocol['scientific'])
    previous.atomic_json(output / 'launch.json', dict(configuration=dedicated,
        source_config_sha256=previous.digest(config_path), results_directory=str(output)))
    print(f'5 informative M=7 jobs; Corrected / CPLEX-Default; seeds=7,19,29,41,53\n'
          f'Maximum 2 workers; 10 GiB each, 20 GiB total; 1 CPLEX thread; 3600 s\n'
          f'Results: {output}', flush=True)

    fences = CampaignMemoryFence(args.scope_unit, 10 * GIB, 20 * GIB)
    try:
        code = previous.execute_campaign(jobs, c, output, protocol, memory_fence=fences)
        # Export saved records only; no extra solve, benchmark, or policy check.
        from report import write_csv
        saved = previous.read_results(output)
        rows = [saved[job['job_id']] for job in jobs if job['job_id'] in saved]
        if rows:
            write_csv(output / 'runs.csv', rows)
        return code
    finally:
        fences.close()


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, StopIteration) as exc:
        print(f'Campaign not completed: {exc}', file=sys.stderr)
        sys.exit(2)
