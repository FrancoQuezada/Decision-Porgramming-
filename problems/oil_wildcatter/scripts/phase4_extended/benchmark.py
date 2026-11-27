"""Single-mode Linux process scheduler. Importing this module never starts work."""
import argparse
import contextlib
import ctypes
import fcntl
import hashlib
import json
import math
import os
import platform
from pathlib import Path
import signal
import subprocess
import sys
import time

try:
    import tomllib as toml
except ImportError:
    import toml

from prepare import digest, prepare
from worker_contract import THREAD_ENV, command_for_job
from scheduling import admission_details, explain_block, reservation_details, launch_memory
from resource_monitor import ProcessTreeSampler
import protocol as campaign_protocol

ROOT = Path(__file__).resolve().parents[4]
GIB = 1024 ** 3
CONFIG = ROOT / 'experiments/phase4_extended/config.toml'
RETRYABLE = {'INTERRUPTED'}
FAILED = {'ERROR', 'WORKER_EXIT', 'INITIALIZATION_TIMEOUT', 'VALIDATION_TIMEOUT'}


def read_toml(path):
    return toml.loads(Path(path).read_text())


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f'.{os.getpid()}.tmp')
    with tmp.open('w') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def load_config(path):
    c = read_toml(path)
    h, p, lim, e = (c[k] for k in ('hardware', 'parallelism', 'limits', 'execution'))
    if h['threads_per_job'] != 1 or not 1 <= h['max_concurrent_jobs'] <= 12:
        raise ValueError('One thread per job and at most twelve workers are mandatory')
    for tier in ('small','medium','large'):
        if not 1 <= p[tier + '_max_jobs'] <= 12:
            raise ValueError(f'{tier} concurrency must be between 1 and 12')
    for algorithm in ('original','corrected','irbb'):
        values=c['memory_reservations'][algorithm+'_gib_by_tests']
        if len(values)!=8 or any(not math.isfinite(v) or not 0<v<=lim['per_job_memory_gib'] for v in values):
            raise ValueError('Method reservations require eight positive finite values within per-job budget')
    if not 0 < lim['per_job_memory_gib'] <= 16:
        raise ValueError('Per-job memory must be at most 16 GiB')
    if not 0 < h['global_experiment_ram_gib'] <= 24:
        raise ValueError('Global experimental memory must be at most 24 GiB')
    if not math.isfinite(h['reserved_system_ram_gib']) or h['reserved_system_ram_gib']<3:
        raise ValueError('At least 3 GiB of available memory must remain for the system')
    if not isinstance(e['target_concurrent_jobs'],int) or not 1<=e['target_concurrent_jobs']<=12:
        raise ValueError('Target concurrency must be an integer between 1 and 12')
    if h['global_experiment_ram_gib'] + h['reserved_system_ram_gib'] > h['total_ram_gib']:
        raise ValueError('Configured RAM budgets exceed hardware RAM')
    if h['logical_processors'] < h['max_concurrent_jobs']:
        raise ValueError('Worker count exceeds configured processors')
    if not 1 <= c['experiments']['min_tests'] <= c['experiments']['max_tests'] <= 8:
        raise ValueError('Supported range is M=1..8')
    if c['experiments']['instances_per_size'] != 5 or e['run_on_setup'] or not e['resume_completed']:
        raise ValueError('Require N=5, run_on_setup=false and resume_completed=true')
    if not 0 < e['poll_seconds'] <= 1 or lim['time_seconds'] <= 0:
        raise ValueError('Positive time limit and polling interval <=1s required')
    if not e['poll_seconds']<=e['tree_scan_seconds']<=1:
        raise ValueError('Process-tree discovery must be between poll_seconds and 1 second')
    if not 0<c['memory_reservations']['calibrated_min_gib']<=lim['per_job_memory_gib']:
        raise ValueError('Invalid calibrated reservation floor')
    for key in ('initialization_seconds', 'validation_seconds', 'termination_grace_seconds'):
        if lim[key] <= 0:
            raise ValueError(f'{key} must be positive')
    if e['idle_timeout_seconds']<=0 or e['queue_notice_seconds']<=0:
        raise ValueError('Idle timeout and queue notice interval must be positive')
    for k, v in c['memory_estimates'].items():
        if v <= 0:
            raise ValueError(f'Memory estimate {k} must be positive')
    solver = read_toml(ROOT / e['solver_config'])
    if solver['common'].get('CPXPARAM_Threads') != 1:
        raise ValueError('CPLEX must use one optimization thread')
    for name in ('CPLEX-PaperStyle', 'CPLEX-Default'):
        if solver[name].get('CPXPARAM_Threads', 1) != 1:
            raise ValueError('Solver configurations cannot override the thread limit')
    evidence_path=ROOT/e['memory_calibration']
    evidence=json.loads(evidence_path.read_text())
    if evidence.get('schema')!='phase4-memory-evidence-v2':
        raise ValueError('Unknown memory-calibration schema')
    # The distributed calibration is the frozen historical configuration. Independently
    # verify raw observations wherever present; custom calibrations require all sources.
    frozen = digest(evidence_path) == 'de79e2cc28d1c48dcff440587c5243b29f80f7ec5f680026c92d3fa7c0942394'
    for path,expected in evidence['sources'].items():
        if frozen and not (ROOT/path).exists():
            continue
        if digest(ROOT/path)!=expected:
            raise ValueError('Memory-calibration source checksum changed: '+path)
    c['_memory_calibration']=dict(evidence,file_sha256=digest(evidence_path))
    campaign_protocol.scientific_configuration(c)  # Unknown settings fail closed.
    return c


def tier_of(m):
    return 'small' if m <= 3 else 'medium' if m == 4 else 'large'


def model_estimate(instance, algorithm, c):
    if algorithm == 'irbb':
        return {}
    m = instance['tests']
    r = instance['states'] if algorithm == 'original' else instance['reports'] + 1
    y = 2 * (2 * r) ** m
    variables = y + 2 * r ** m + 2 * m
    terms = 2 * r ** (2 * m) + (m + 1) * y if algorithm == 'original' else (m + 2) * y
    e = c['memory_estimates']
    memory = math.ceil(e['safety_factor'] * (e['base_gib'] * GIB +
                       e['bytes_per_variable'] * variables +
                       e['bytes_per_matrix_term'] * terms + e['bytes_per_coefficient'] * y))
    return dict(estimated_variables=variables, estimated_constraints=4 * r ** m + 3 * m,
                estimated_matrix_terms=terms, estimated_memory_bytes=memory)


def make_jobs(manifest, c):
    jobs = []
    selected = []
    for instance in manifest['instances']:
        e = c['experiments']
        if not e['min_tests'] <= instance['tests'] <= e['max_tests']:
            continue
        selected.append(instance)
        if instance['dataset'] == 'original':
            if instance['seed_index'] not in e['original_seed_indices'] or instance['profile'] != 'original':
                raise ValueError('Manifest selection differs from configuration; run prepare')
        elif instance['dataset'] == 'informative':
            if instance['seed'] not in e['informative_seeds'] or instance['profile'] != 'standard':
                raise ValueError('Manifest selection differs from configuration; run prepare')
        else:
            raise ValueError('Unexpected dataset in manifest')
        for algorithm in ('original', 'corrected', 'irbb'):
            for solver in (('none',) if algorithm == 'irbb' else ('CPLEX-PaperStyle', 'CPLEX-Default')):
                job = dict(instance, algorithm=algorithm, solver_configuration=solver,
                           job_id=f"{instance['instance_id']}__{algorithm}__{solver}",
                           tier=tier_of(instance['tests']))
                job.update(model_estimate(instance, algorithm, c))
                job.update(reservation_details(job,c))
                jobs.append(job)
    for dataset in ('original', 'informative'):
        for m in range(c['experiments']['min_tests'], c['experiments']['max_tests'] + 1):
            group = [i for i in selected if i['dataset'] == dataset and i['tests'] == m]
            if len(group) != 5 or len({i['seed'] for i in group}) != 5:
                raise ValueError(f'Manifest must contain five distinct seeds for {dataset}, M={m}')
    if len({j['job_id'] for j in jobs}) != len(jobs):
        raise ValueError('Duplicate job identifiers')
    return sorted(jobs, key=lambda j: (j['tests'], j['instance_id'], j['algorithm'], j['solver_configuration']))


def permanent_exclusion(job, c):
    capacity = min(c['limits']['per_job_memory_gib'], c['hardware']['global_experiment_ram_gib']) * GIB
    return job['reservation_bytes'] > capacity


def admission(job, active, c, available):
    return admission_details(job,active,c,available)['admitted']


def available_memory():
    fields = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    return int(fields['MemAvailable'].split()[0]) * 1024


def process_memory(pid):
    """One-shot helper; the campaign retains one cached sampler per worker."""
    return ProcessTreeSampler(pid,discovery_seconds=0).sample(time.monotonic())


def concurrency_stats(intervals, start, end):
    """Time-weighted live process count over an interval, including the job itself."""
    if end <= start:
        return dict(min=None, max=None, mean=None)
    points = sorted({start, end} | {t for a, b in intervals for t in (a, b) if start < t < end})
    counts, area = [], 0.
    for left, right in zip(points, points[1:]):
        mid = (left + right)/2
        count = sum(a <= mid < b for a, b in intervals)
        counts.append(count)
        area += count * (right-left)
    return dict(min=min(counts), max=max(counts), mean=area/(end-start))


def live_marker(marker):
    try:
        record = json.loads(marker.read_text())
        fields = Path(f"/proc/{record['pid']}/stat").read_text().split(') ', 1)[1].split()
        return fields[19] == record['proc_start_ticks'] and fields[0] != 'Z'
    except (FileNotFoundError, KeyError, ProcessLookupError):
        return False


def child_guard():
    # Linux parent-death signal prevents an orphaned optimizer after scheduler kill.
    parent = os.getppid()
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGTERM) != 0:
        os._exit(125)
    if os.getppid() != parent or parent == 1:
        os.kill(os.getpid(), signal.SIGTERM)


def stop_process(proc, grace):
    if proc.poll() is not None:
        return
    with contextlib.suppress(ProcessLookupError):
        os.killpg(proc.pid, signal.SIGTERM)
    try:
        proc.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()


def fingerprint(c, manifest):
    return campaign_protocol.build_fingerprint(ROOT,c,manifest)


def environment_record(c):
    def git(repo, *args):
        return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
    return dict(python=sys.version, platform=platform.platform(), cpu_logical_processors=os.cpu_count(),
                cpu_model=next((line.split(':',1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                                if line.startswith('model name')), 'unknown'),
                meminfo=Path('/proc/meminfo').read_text(), root_commit=git(ROOT,'rev-parse','HEAD'),
                root_status=git(ROOT,'status','--short'), thread_environment=THREAD_ENV,
                external_commit=git(ROOT/'external/Decision-Programming-new-formulation','rev-parse','HEAD'),
                external_status=git(ROOT/'external/Decision-Programming-new-formulation','status','--porcelain'),
                recorded_unix_time=time.time(), configured_hardware=c['hardware'])


def terminal_path(output, job):
    return output / 'jobs' / (job['job_id'] + '.json')


def read_results(output):
    return {p.stem: json.loads(p.read_text()) for p in (output / 'jobs').glob('*.json')}


def finalize_gap(row,c):
    if row.get('best_feasible_objective') is not None and row.get('best_upper_bound') is not None:
        gap = row['best_upper_bound'] - row['best_feasible_objective']
        tol = max(c['tolerances']['absolute'], c['tolerances']['relative'] *
                  max(abs(row['best_upper_bound']), abs(row['best_feasible_objective'])))
        if gap < -tol:
            row.update(status='ERROR', termination_reason='INCONSISTENT_BOUND', certified_optimal=False)
            row.pop('relative_gap',None)
            row.pop('absolute_gap',None)
        else:
            row['absolute_gap'] = max(0, gap)
            row['relative_gap'] = max(0, gap) / max(1, abs(row['best_feasible_objective']))


def completed_limits(row,c):
    if row.get('elapsed', 0) > c['limits']['time_seconds']:
        row.update(status='TIME_LIMIT', termination_reason='FULL_PROCEDURE_TIME_LIMIT', certified_optimal=False)
    if (row.get('process_high_water_bytes') or row.get('self_high_water_bytes') or 0) > c['limits']['per_job_memory_gib'] * GIB:
        row.update(status='MEMORY_LIMIT', termination_reason='OBSERVED_HIGH_WATER_EXCEEDS_LIMIT', certified_optimal=False)


def recover_completed(jobs, output,c):
    """Recover results committed by a worker before a scheduler crash."""
    for job in jobs:
        if terminal_path(output,job).exists():
            continue
        attempts = sorted((output / 'attempts' / job['job_id']).glob('[0-9]*'))
        if not attempts:
            continue
        folder = attempts[-1]
        marker = folder / 'running.json'
        if marker.exists() and live_marker(marker):
            raise RuntimeError('Previous worker is still alive; wait for cleanup before resuming: ' + job['job_id'])
        record, final = folder / 'record.json', folder / 'result.toml'
        if record.exists():
            row=json.loads(record.read_text())
            completed_limits(row,c)
            atomic_json(terminal_path(output,job), row)
        elif final.exists():
            row = dict(job, **read_toml(final), attempted=True, checkpoint_available=True,
                       parent_metrics_unavailable=True, recovered_after_scheduler_exit=True)
            if row.get('self_high_water_bytes'):
                row['process_high_water_bytes'] = row['self_high_water_bytes']
                row['peak_observed_rss_bytes'] = row['self_high_water_bytes']
            finalize_gap(row,c)
            completed_limits(row,c)
            atomic_json(terminal_path(output,job),row)


def job_states(jobs, output):
    results = read_results(output)
    counts = dict(pending=0, running=0, interrupted=0, failed=0, completed=0)
    for job in jobs:
        row = results.get(job['job_id'])
        if row:
            status = row['status']
            category = 'interrupted' if status == 'INTERRUPTED' else 'failed' if status in FAILED else 'completed'
        else:
            category = 'pending'
            for marker in (output / 'attempts' / job['job_id']).glob('*/running.json'):
                try:
                    if live_marker(marker):
                        category = 'running'
                    else:
                        category = 'interrupted'
                except (FileNotFoundError, KeyError):
                    category = 'interrupted'
        counts[category] += 1
    return counts


def execute_campaign(jobs, c, output, protocol, command_factory=None, memory_reader=available_memory,
                     retry_failed=False, event_callback=None, resource_probe=None, memory_fence=None):
    """command_factory injection is solely for isolated infrastructure tests."""
    output.mkdir(parents=True, exist_ok=True)
    with (output / '.scheduler.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another scheduler holds this campaign lock')
        provenance=campaign_protocol.authorize_execution(output,protocol,atomic_json)
        if command_factory is None and not (output/'environment.json').exists():
            atomic_json(output/'environment.json',environment_record(c))
        recover_completed(jobs,output,c)
        existing = read_results(output)
        queue = [j for j in jobs if j['job_id'] not in existing or
                 existing[j['job_id']]['status'] in RETRYABLE or
                 (retry_failed and existing[j['job_id']]['status'] in FAILED)]
        for job in queue:
            for marker in (output / 'attempts' / job['job_id']).glob('*/running.json'):
                if live_marker(marker):
                    raise RuntimeError('Previous worker is still alive; wait for cleanup before resuming: ' + job['job_id'])
        active = []
        lifetimes = []
        last_notice = 0
        last_target_notice = float('-inf')
        idle_since = None
        resource_blocked = False
        cancelled = False
        log = (output / 'scheduler.jsonl').open('a', buffering=1)

        def event(kind, **fields):
            data = dict(event=kind, unix_time=time.time(), **provenance, **fields)
            log.write(json.dumps(data, allow_nan=False) + '\n')
            if event_callback:
                event_callback(data)

        def finish(a, forced=None):
            proc, job, folder = a['proc'], a['job'], a['folder']
            if forced:
                stop_process(proc, c['limits']['termination_grace_seconds'])
            fence = a.get('memory_fence')
            memory_metrics = {}
            if fence is not None:
                # Kill any remaining descendants before releasing this worker's slot.
                fence.stop()
                memory_metrics = fence.snapshot()
                if memory_metrics['cgroup_memory_events'].get('oom_kill', 0):
                    forced = 'MEMORY_LIMIT'
            a['lifetime'][1] = time.monotonic()
            row = dict(job, status=forced or 'WORKER_EXIT', termination_reason=forced or 'WORKER_EXIT',
                       attempted=True, checkpoint_available=False, certified_optimal=False,
                       feasibility_status='UNAVAILABLE', peak_observed_rss_bytes=a['peak'],
                       process_high_water_bytes=a['hwm'], memory_sampling_seconds=c['execution']['poll_seconds'],
                       process_wall_seconds=time.monotonic() - a['launch'], attempt=a['attempt'],
                       returncode=proc.poll(), concurrency_scope='worker lifetime, including startup')
            row['resource_monitor']=dict(rss_interval_seconds=c['execution']['poll_seconds'],
                tree_scan_seconds=c['execution']['tree_scan_seconds'],samples=a['memory_samples'],
                tree_scans=a['sampler'].tree_scans,proc_status_reads=a['sampler'].status_reads)
            # The complete solve snapshot is recoverable even if validation is killed.
            saved = folder / 'solved.toml'
            final = folder / 'result.toml'
            if saved.exists():
                row.update(read_toml(saved))
                row['checkpoint_available'] = True
            if final.exists():
                row.update(read_toml(final))
                # Cancellation after worker completion must not repeat that solve.
                if forced == 'INTERRUPTED':
                    forced = None
            row['process_high_water_bytes'] = max(row['process_high_water_bytes'], row.get('self_high_water_bytes', 0))
            row['peak_observed_rss_bytes'] = max(row['peak_observed_rss_bytes'], row['process_high_water_bytes'])
            for field in ('process_high_water_bytes','peak_observed_rss_bytes'):
                if row[field] == 0:
                    row[field] = None
            if 'started' not in a and (folder / 'started.toml').exists():
                a['started'] = read_toml(folder / 'started.toml')['monotonic_seconds']
            observed = concurrency_stats(lifetimes, a['launch'], a['lifetime'][1])
            row.update(concurrency_min=observed['min'], concurrency_max=observed['max'],
                       concurrency_mean=observed['mean'])
            if 'started' in a:
                row['initialization_seconds'] = a['started'] - a['launch']
                end = min(a['lifetime'][1], a['started'] + row.get('elapsed', a['lifetime'][1] - a['started']))
                solve_concurrency = concurrency_stats(lifetimes, a['started'], end)
                row.update(solve_concurrency_min=solve_concurrency['min'], solve_concurrency_max=solve_concurrency['max'],
                           solve_concurrency_mean=solve_concurrency['mean'],
                           competing_workers_mean=(solve_concurrency['mean']-1 if solve_concurrency['mean'] is not None else None))
            if forced:
                row.update(status=forced, termination_reason=forced, certified_optimal=False)
            if not forced:
                completed_limits(row,c)
            if 'started' in a and 'elapsed' not in row:
                row['elapsed_censored_seconds'] = min(c['limits']['time_seconds'], time.monotonic() - a['started'])
            # Error/timeout without a recoverable certificate must retain missing gaps.
            finalize_gap(row,c)
            row.update(memory_metrics)
            atomic_json(folder / 'record.json', row)
            atomic_json(terminal_path(output, job), row)
            (folder / 'running.json').unlink(missing_ok=True)
            a['log'].close()
            if fence is not None:
                fence.close()
            event('finished', job_id=job['job_id'], status=row['status'])
            print(f"{job['job_id']}: {row['status']}", flush=True)

        def sample_memory(worker,now):
            worker['rss'],hwm=(resource_probe(worker['proc'].pid) if resource_probe else worker['sampler'].sample(now))
            worker['peak']=max(worker['peak'],worker['rss'])
            worker['hwm']=max(worker['hwm'],hwm)
            worker['memory_samples']+=1

        def refresh_memory():
            for worker in active:
                sample_memory(worker,time.monotonic())

        old_handlers = {}
        def interrupt(signum, frame):
            raise KeyboardInterrupt
        for sig in (signal.SIGTERM, signal.SIGINT):
            old_handlers[sig] = signal.signal(sig, interrupt)
        try:
            while queue or active:
                now = time.monotonic()
                for a in list(active):
                    sample_memory(a,now)
                    started = a['folder'] / 'started.toml'
                    if started.exists() and 'started' not in a:
                        marker = read_toml(started)
                        # Both workers and scheduler use Linux CLOCK_MONOTONIC.
                        a['started'] = marker['monotonic_seconds']
                    solved = a.get('solved',False) or (a['folder'] / 'solved.toml').exists()
                    a['solved']=solved
                    reason = None
                    if a['rss'] > c['limits']['per_job_memory_gib'] * GIB:
                        reason = 'MEMORY_LIMIT'
                    elif 'started' not in a and now - a['launch'] > c['limits']['initialization_seconds']:
                        reason = 'INITIALIZATION_TIMEOUT'
                    elif 'started' in a and not solved and now - a['started'] > c['limits']['time_seconds']:
                        reason = 'TIME_LIMIT'
                    elif solved:
                        a.setdefault('validation_started', now)
                        if now - a['validation_started'] > c['limits']['validation_seconds']:
                            reason = 'VALIDATION_TIMEOUT'
                    if reason or a['proc'].poll() is not None:
                        finish(a, reason)
                        active.remove(a)
                # Include initialization, validation and each process's descendants.
                while active and (sum(a['rss'] for a in active)>c['hardware']['global_experiment_ram_gib']*GIB or
                                  memory_reader()<c['hardware']['reserved_system_ram_gib']*GIB):
                    victim = max(active, key=lambda a: a['rss'])
                    reason='GLOBAL_MEMORY_LIMIT' if sum(a['rss'] for a in active)>c['hardware']['global_experiment_ram_gib']*GIB else 'SYSTEM_MEMORY_PRESSURE'
                    finish(victim, reason)
                    active.remove(victim)
                    refresh_memory()
                # One consistent RSS/MemAvailable snapshot per admission batch.
                # New launches have RSS=0 in this snapshot and reserve their full growth.
                available_snapshot=memory_reader()
                denied=set()
                for job in list(queue):
                    if len(active)>=c['hardware']['max_concurrent_jobs']:
                        break
                    if permanent_exclusion(job, c):
                        row = dict(job, **provenance,status='SKIPPED_RESOURCE', termination_reason='ESTIMATED_MEMORY_EXCEEDS_BUDGET',
                                   attempted=False, certified_optimal=False, feasibility_status='UNAVAILABLE')
                        atomic_json(terminal_path(output, job), row)
                        event('excluded', job_id=job['job_id'], estimated_bytes=job.get('estimated_memory_bytes'))
                        queue[:]=[j for j in queue if j['job_id']!=job['job_id']]
                        continue
                    signature=(job['tier'],job['reservation_bytes'],launch_memory(job,c))
                    if signature in denied:
                        continue
                    if not admission(job, active, c, available_snapshot):
                        denied.add(signature)
                        continue
                    job=dict(job,**provenance)
                    folder = output / 'attempts' / job['job_id']
                    attempt = 1 + max((int(p.name) for p in folder.glob('[0-9]*') if p.is_dir()), default=0)
                    folder = folder / f'{attempt:04d}'
                    folder.mkdir(parents=True)
                    atomic_json(folder / 'job.json', job)
                    # Worker needs only TOML and accepts instance/method via arguments.
                    command = command_factory(job, folder) if command_factory else command_for_job(job,c,folder,ROOT)
                    worker_log = (folder / 'worker.log').open('wb')
                    fence = memory_fence.new_job(job, folder) if memory_fence is not None else None
                    def guarded_launch():
                        child_guard()
                        if fence is not None:
                            fence.attach()
                    launch = time.monotonic()
                    try:
                        proc = subprocess.Popen(command, cwd=ROOT, env=dict(os.environ, **THREAD_ENV),
                                                stdin=subprocess.DEVNULL, stdout=worker_log, stderr=subprocess.STDOUT,
                                                start_new_session=True, preexec_fn=guarded_launch)
                    except BaseException:
                        worker_log.close()
                        if fence is not None:
                            fence.stop()
                            fence.close()
                        raise
                    # Guard PID reuse in read-only status/orphan recovery.
                    try:
                        ticks = Path(f'/proc/{proc.pid}/stat').read_text().split(') ', 1)[1].split()[19]
                    except FileNotFoundError:
                        ticks = None
                    atomic_json(folder / 'running.json', dict(pid=proc.pid, proc_start_ticks=ticks,
                                                            scheduler_pid=os.getpid()))
                    lifetime = [launch, float('inf')]
                    lifetimes.append(lifetime)
                    active.append(dict(job=job, proc=proc, folder=folder, log=worker_log, launch=launch,
                                       lifetime=lifetime,
                                       attempt=attempt, rss=0, peak=0, hwm=0,memory_samples=0,
                                       memory_fence=fence,
                                       sampler=ProcessTreeSampler(proc.pid,c['execution']['tree_scan_seconds'])))
                    queue[:]=[j for j in queue if j['job_id']!=job['job_id']]
                    event('launched', job_id=job['job_id'], pid=proc.pid, concurrency=len(active))
                if active or not queue:
                    idle_since=None
                elif idle_since is None:
                    idle_since=time.monotonic()
                    last_notice=0
                target=c['execution']['target_concurrent_jobs']
                if (queue and len(active)<target<=len(active)+len(queue) and
                    now-last_target_notice>=c['execution']['queue_notice_seconds']):
                    limits=[admission_details(j,active,c,available_snapshot) for j in queue]
                    event('target_concurrency_unmet',target=target,active=len(active),pending=len(queue),blocked_jobs=limits)
                    print(f'TARGET_CONCURRENCY_UNMET target={target}; active={len(active)}; pending={len(queue)}; '+
                          explain_block(min(limits,key=lambda d:d['required_available_bytes'])),flush=True)
                    last_target_notice=now
                if queue and (now - last_notice >= c['execution']['queue_notice_seconds'] or
                              (not active and time.monotonic()-idle_since>=c['execution']['idle_timeout_seconds'])):
                    # Explain the same snapshot used for the admission decision.
                    # A second, fluctuating reading must not create a busy retry loop.
                    available=available_snapshot
                    blocked=[admission_details(j,active,c,available) for j in queue]
                    event('queued',count=len(queue),active=len(active),blocked_jobs=blocked)
                    print(f'{len(queue)} queued; {len(active)} active; '+explain_block(blocked[0]),flush=True)
                    atomic_json(output/'scheduler_state.json',dict(state='WAITING_RESOURCES',queued=len(queue),
                        active=len(active),blocked_jobs=blocked,**provenance))
                    last_notice = now
                if queue and not active and time.monotonic()-idle_since>=c['execution']['idle_timeout_seconds']:
                    event('resource_blocked',count=len(queue),idle_seconds=time.monotonic()-idle_since)
                    print('RESOURCE_BLOCKED: idle timeout reached; queued jobs remain pending. Resume after resources are available.',flush=True)
                    atomic_json(output/'scheduler_state.json',dict(state='RESOURCE_BLOCKED',queued=len(queue),active=0,
                        blocked_jobs=blocked,**provenance))
                    resource_blocked=True
                    break
                if queue or active:
                    time.sleep(max(0,c['execution']['poll_seconds']-(time.monotonic()-now)))
        except KeyboardInterrupt:
            cancelled = True
        finally:
            for sig in old_handlers:
                signal.signal(sig,signal.SIG_IGN)
            for a in list(active):
                finish(a, 'INTERRUPTED')
            log.close()
            for sig, handler in old_handlers.items():
                signal.signal(sig, handler)
        if not resource_blocked:
            atomic_json(output/'scheduler_state.json',dict(state='INTERRUPTED' if cancelled else 'COMPLETE',
                queued=len(queue),active=0,**provenance))
        return 130 if cancelled else 75 if resource_blocked else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'plan', 'run', 'resume', 'status', 'summarize','migrate'))
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--tier', choices=('all', 'small', 'medium', 'large'), default='all')
    parser.add_argument('--retry-failed', action='store_true')
    parser.add_argument('--apply',action='store_true',help='Apply an audited metadata-only migration; default is read-only audit')
    a = parser.parse_args(argv)
    if a.apply and a.command!='migrate':
        parser.error('--apply is only valid for migrate')
    if a.command=='migrate' and a.tier!='all':
        parser.error('Migration audits the complete campaign; omit --tier')
    c = load_config(a.config)
    if a.command == 'prepare':
        payload = prepare(ROOT, c)
        print(f"Selected and hash-verified {len(payload['instances'])} frozen inputs; no solves")
        return 0
    manifest = json.loads((ROOT / c['execution']['manifest']).read_text())
    jobs = make_jobs(manifest, c)
    if a.tier != 'all':
        jobs = [j for j in jobs if j['tier'] == a.tier]
    output = ROOT / c['execution']['output_directory']
    if a.command == 'plan':
        print(f'{len(jobs)} jobs; N=5 per dataset and M; IRBB scheduled once per instance')
        print('instance / method / configuration / reserved GiB / admission estimate')
        for j in jobs:
            state = 'SKIPPED_RESOURCE (estimate)' if permanent_exclusion(j, c) else 'eligible; requires live admission'
            print(f"{j['job_id']} {j['reservation_bytes']/GIB:.3f} GiB {state}")
    elif a.command == 'status':
        print(json.dumps(job_states(jobs, output), indent=2))
    elif a.command == 'summarize':
        from report import summarize
        summarize(jobs, c, output)
    elif a.command=='migrate':
        result=campaign_protocol.migrate(output,fingerprint(c,manifest),jobs,c,ROOT,atomic_json,read_toml,live_marker,apply=a.apply)
        print(json.dumps(result,indent=2,sort_keys=True))
    else:
        # Fail before any worker starts if inputs or solver controls were changed.
        for j in jobs:
            if digest(ROOT / j['instance']) != j['file_sha256']:
                raise ValueError('Frozen snapshot checksum differs: ' + j['instance'])
        return execute_campaign(jobs, c, output, fingerprint(c, manifest), retry_failed=a.retry_failed)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, FileNotFoundError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        sys.exit(2)
