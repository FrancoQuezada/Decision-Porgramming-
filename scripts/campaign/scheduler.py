"""Shared Linux scheduler for isolated Oil benchmark workers."""
import contextlib
import ctypes
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

try:
    import tomllib as toml
except ImportError:
    import toml

from scheduling import GIB, admission_details, explain_block, launch_memory
from resource_monitor import ProcessTreeSampler
import protocol as campaign_protocol

ROOT = Path(__file__).resolve().parents[2]
THREAD_ENV = {k: "1" for k in ("JULIA_NUM_THREADS", "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")}
RETRYABLE = {"INTERRUPTED"}
MEMORY_STOPS = {"MEMORY_LIMIT", "GLOBAL_MEMORY_LIMIT", "SYSTEM_MEMORY_PRESSURE", "OUT_OF_MEMORY"}
FAILED = {"ERROR", "WORKER_EXIT", "INITIALIZATION_TIMEOUT", "VALIDATION_TIMEOUT"}
RETRY_ON_REQUEST = FAILED | MEMORY_STOPS | {"TIME_LIMIT"}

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
            plan = json.loads((folder / "job.json").read_text())
            row = dict(plan, **read_toml(final), attempt=int(folder.name), attempted=True, checkpoint_available=True,
                       parent_metrics_unavailable=True, recovered_after_scheduler_exit=True)
            if row.get('self_high_water_bytes'):
                row['process_high_water_bytes'] = row['self_high_water_bytes']
                row['peak_observed_rss_bytes'] = row['self_high_water_bytes']
            finalize_gap(row,c)
            completed_limits(row,c)
            atomic_json(record,row)
            atomic_json(terminal_path(output,job),row)


def job_states(jobs, output):
    results = read_results(output)
    counts = dict(pending=0, running=0, interrupted=0, failed=0, completed=0,
                  certified=0, timeouts=0, memory_limits=0, resource_exclusions=0)
    for job in jobs:
        row = results.get(job["job_id"])
        markers = list((output/"attempts"/job["job_id"]).glob("*/running.json"))
        status = row["status"] if row else None
        if any(live_marker(marker) for marker in markers):
            category = "running"
        elif status=="INTERRUPTED" or (not row and markers):
            category = "interrupted"
        elif status in FAILED:
            category = "failed"
        else:
            category = "completed" if row else "pending"
        counts["certified"] += status=="OPTIMAL" and row.get("certified_optimal") is True
        counts["timeouts"] += status=="TIME_LIMIT"
        counts["memory_limits"] += status in MEMORY_STOPS
        counts["resource_exclusions"] += status=="SKIPPED_RESOURCE"
        counts[category] += 1
    return counts


@contextlib.contextmanager
def scheduler_lock():
    """One admission budget for all Oil schedulers in this workspace."""
    directory = ROOT / "experiments/results"
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".oil-scheduler.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another Oil scheduler holds the global resource lock") from exc
        for marker in directory.glob("**/attempts/*/*/running.json"):
            if live_marker(marker):
                raise RuntimeError(f"A previous scheduler still has a live worker: {marker}")
        yield lock


def monitoring_status(jobs, output):
    counts = job_states(jobs, output)
    now = time.monotonic()
    snapshot = output / "scheduler_state.json"
    state = json.loads(snapshot.read_text()) if snapshot.exists() else {}
    active = []
    for job in jobs:
        for marker in (output / "attempts" / job["job_id"]).glob("*/running.json"):
            if live_marker(marker):
                try:
                    record = json.loads(marker.read_text())
                except FileNotFoundError:
                    continue
                active.append(dict(job_id=job["job_id"], instance=job["instance_id"],
                                   method=job["method"], tests=job["tests"], pid=record["pid"],
                                   elapsed_seconds=max(0, now-record["launch_monotonic"])
                                   if "launch_monotonic" in record else None))
    state.pop("blocked_jobs", None)
    state["state"] = "RUNNING" if active else state.get("state", "PREPARED")
    if not active and state["state"]=="RUNNING":
        state["state"]="WAITING_RESOURCES" if counts["pending"] else "INTERRUPTED"
    state["available_memory_bytes"] = available_memory()
    state["active_jobs"] = active
    state["experimental_rss_bytes"] = state.get("experimental_rss_bytes") if active else 0
    return dict(campaign=output.name, directory=str(output), total=len(jobs), **counts, **state)


def execute_campaign(jobs, c, output, protocol, command_factory, memory_reader=available_memory,
                     retry_failed=False, event_callback=None, resource_probe=None, memory_fence=None, lock=None, session=None):
    """command_factory injection is solely for isolated infrastructure tests."""
    output.mkdir(parents=True, exist_ok=True)
    with scheduler_lock() if lock is None else contextlib.nullcontext(), \
            (output / '.scheduler.lock').open('a') as local_lock:
        try:
            fcntl.flock(local_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another scheduler holds this campaign lock')
        provenance=campaign_protocol.authorize_execution(output,protocol,atomic_json)
        if session is not None:
            provenance["execution_session"]=session
        max_workers=min(c["hardware"]["max_concurrent_jobs"],len(os.sched_getaffinity(0)))
        recover_completed(jobs,output,c)
        existing = read_results(output)
        queue = [j for j in jobs if j['job_id'] not in existing or
                 existing[j['job_id']]['status'] in RETRYABLE or
                 (retry_failed and existing[j['job_id']]['status'] in RETRY_ON_REQUEST)]
        for job in queue:
            for marker in (output / 'attempts' / job['job_id']).glob('*/running.json'):
                if live_marker(marker):
                    raise RuntimeError('Previous worker is still alive; wait for cleanup before resuming: ' + job['job_id'])
        active = []
        lifetimes = []
        start = time.monotonic()
        last_snapshot = 0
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
                warmup=read_toml(folder/'started.toml').get('warmup_seconds')
                if warmup is not None:
                    row['warmup_seconds']=warmup
                    row['initialization_excluding_warmup_seconds']=max(0,row['initialization_seconds']-warmup)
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

        def snapshot(state, now, **extra):
            atomic_json(output/'scheduler_state.json', dict(state=state, queued=len(queue),
                active=len(active), elapsed_seconds=now-start, experimental_rss_bytes=sum(a['rss'] for a in active),
                **provenance, **extra))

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
                    if len(active)>=max_workers:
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
                    command = command_factory(job, folder)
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
                    lifetime = [launch, float('inf')]
                    lifetimes.append(lifetime)
                    active.append(dict(job=job, proc=proc, folder=folder, log=worker_log, launch=launch,
                                       lifetime=lifetime,
                                       attempt=attempt, rss=0, peak=0, hwm=0,memory_samples=0,
                                       memory_fence=fence,
                                       sampler=ProcessTreeSampler(proc.pid,c['execution']['tree_scan_seconds'])))
                    # Guard PID reuse in read-only status/orphan recovery.
                    try:
                        ticks = Path(f'/proc/{proc.pid}/stat').read_text().split(') ', 1)[1].split()[19]
                    except FileNotFoundError:
                        ticks = None
                    atomic_json(folder / 'running.json', dict(pid=proc.pid, proc_start_ticks=ticks,
                                                            scheduler_pid=os.getpid(), launch_monotonic=launch))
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
                    snapshot('WAITING_RESOURCES', now, blocked_jobs=blocked)
                    last_notice = now
                if queue and not active and time.monotonic()-idle_since>=c['execution']['idle_timeout_seconds']:
                    event('resource_blocked',count=len(queue),idle_seconds=time.monotonic()-idle_since)
                    print('RESOURCE_BLOCKED: idle timeout reached; queued jobs remain pending. Resume after resources are available.',flush=True)
                    snapshot('RESOURCE_BLOCKED', now, blocked_jobs=blocked)
                    resource_blocked=True
                    break
                if now-last_snapshot >= 1:
                    snapshot('RUNNING' if active else 'WAITING_RESOURCES', now)
                    last_snapshot=now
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
            active.clear()
            snapshot('INTERRUPTED' if cancelled else 'COMPLETE', time.monotonic())
        return 130 if cancelled else 75 if resource_blocked else 0
