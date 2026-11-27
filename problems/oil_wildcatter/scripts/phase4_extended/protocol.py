"""Scientific compatibility, operational epochs and explicit v1 migration.

No optimization imports. Migration never rewrites a result or attempt artifact.
"""
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import time

from prepare import digest

SCHEMA='phase4-extended-protocol-v2'
LEGACY_SCHEDULER_SHA256='cb2ece50e04ed20fe05269234683d02b0731880b28e665e43979573dfe76e0e2'
CONTRACT_SHA256='afe0caa62836c0718e17e4a6d32ebeef2f1cb6ea2f8512a5932b9d92bbe1e706'
CONTRACT='problems/oil_wildcatter/scripts/phase4_extended/worker_contract.py'
SCHEDULER='scripts/phase4_extended/benchmark.py'  # key in historical v1 manifests
FIELDS={
    'hardware': {'logical_processors','total_ram_gib','reserved_system_ram_gib',
                 'global_experiment_ram_gib','max_concurrent_jobs','threads_per_job'},
    'parallelism': {'small_max_jobs','medium_max_jobs','large_max_jobs'},
    'limits': {'time_seconds','per_job_memory_gib','initialization_seconds','validation_seconds','termination_grace_seconds'},
    'execution': {'run_on_setup','resume_completed','poll_seconds','queue_notice_seconds','warmup',
                  'output_directory','manifest','cplex_project','solver_config','memory_calibration','idle_timeout_seconds',
                  'tree_scan_seconds','target_concurrent_jobs'},
    'experiments': {'min_tests','max_tests','instances_per_size','original_seed_indices','informative_seeds','informative_profile'},
    'tolerances': {'absolute','relative'},
    'memory_reservations': {'small_gib','medium_gib','large_gib','calibrated_min_gib',
                            'original_gib_by_tests','corrected_gib_by_tests','irbb_gib_by_tests'},
    'memory_estimates': {'base_gib','bytes_per_variable','bytes_per_matrix_term','bytes_per_coefficient',
                         'safety_factor','observed_safety_factor','observed_margin_gib','censored_safety_factor',
                         'minimum_samples','reservation_quantum_gib','rss_growth_margin_gib'},
}
JOB_FIELDS=('instance_id','dataset','profile','seed','seed_index','tests','states','reports','instance',
            'instance_hash','file_sha256','raw_snapshot','raw_hash','algorithm','solver_configuration','job_id')


def object_hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def scientific_configuration(c):
    for group,values in c.items():
        if group=='_memory_calibration':
            continue
        if group not in FIELDS or set(values)-FIELDS[group]:
            raise ValueError(f'Unclassified protocol settings: {group}; classify before reuse')
    return dict(experiments=copy.deepcopy(c['experiments']),tolerances=copy.deepcopy(c['tolerances']),
                time_seconds=c['limits']['time_seconds'],threads_per_job=c['hardware']['threads_per_job'],
                warmup=c['execution']['warmup'],cplex_project=c['execution']['cplex_project'],
                solver_config=c['execution']['solver_config'])


def build_fingerprint(root,c,manifest):
    science_files=sorted((root/'src').rglob('*.jl')) + sorted((root/'problems').glob('*/code/**/*.jl'))
    science_files += [root/p for p in ('Project.toml','Manifest.toml','external.lock.toml',
        'problems/oil_wildcatter/scripts/phase4_extended/worker.jl','problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl',
        'problems/oil_wildcatter/scripts/phase4_extended/prepare.py','problems/oil_wildcatter/scripts/phase4_extended/report.py',CONTRACT)]
    science_files += [root/c['execution']['cplex_project']/'Manifest.toml',root/c['execution']['solver_config']]
    science_hashes={str(p.relative_to(root)):digest(p) for p in science_files}
    scientific=dict(configuration=scientific_configuration(c),manifest=manifest,source_hashes=science_hashes,
                    julia_executable=os.environ.get('DP_BENCHMARK_JULIA','julia'))
    operation_files=[p for p in Path(__file__).parent.iterdir() if p.is_file() and
                     (p.suffix in ('.py','.jl','.txt')) and str(p.relative_to(root)) not in science_hashes]
    operations=dict(configuration=copy.deepcopy(c),python=sys.version,
                    source_hashes={str(p.relative_to(root)):digest(p) for p in operation_files})
    return dict(schema=SCHEMA,scientific=scientific,scientific_sha256=object_hash(scientific),
                operational=operations,operational_sha256=object_hash(operations))


def check_fingerprint(p):
    if p.get('schema')!=SCHEMA:
        raise RuntimeError('Legacy protocol requires explicit migration: benchmark.jl migrate --apply')
    for name in ('scientific','operational'):
        if p.get(name+'_sha256')!=object_hash(p[name]):
            raise RuntimeError(f'Invalid {name} fingerprint; refusing reuse')


def authorize_execution(output,current,write):
    """Called under the exclusive scheduler lock, before recovery or launch."""
    path=output/'protocol.json'
    check_fingerprint(current)
    if path.exists():
        baseline=json.loads(path.read_text())
        check_fingerprint(baseline)
        if baseline['scientific']!=current['scientific']:
            raise RuntimeError('Scientific protocol/source/environment changed; existing results cannot be reused')
        verify_legacy_results(output,baseline)
        verify_operational_receipts(output)
    else:
        if any((output/'jobs').glob('*.json')) or any((output/'attempts').glob('*/*/result.toml')):
            raise RuntimeError('Existing results have no protocol; refusing to assign new provenance')
        write(path,current)
    epoch=current['operational_sha256']
    file=output/'operations'/f'{epoch}.json'
    if file.exists():
        if json.loads(file.read_text())!=current['operational']:
            raise RuntimeError('Operational epoch checksum collision or damaged metadata')
    else:
        write(file,current['operational'])
    return dict(scientific_protocol_sha256=current['scientific_sha256'],operational_epoch=epoch)


def legacy_projection(old,current,root):
    if old.get('schema')!='phase4-extended-protocol-v1':
        raise RuntimeError('Only audited v1 protocols can be migrated')
    hashes=copy.deepcopy(old['source_hashes'])
    if hashes.pop(SCHEDULER,None)!=LEGACY_SCHEDULER_SHA256:
        raise RuntimeError('Unknown legacy scheduler; requires a separate source audit')
    if digest(root/'local_archive/legacy_code/scripts/phase4_extended/legacy_scheduler_v1.py.txt')!=LEGACY_SCHEDULER_SHA256:
        raise RuntimeError('Archived v1 scheduler does not match its historical hash')
    if current['scientific']['source_hashes'].get(CONTRACT)!=CONTRACT_SHA256:
        raise RuntimeError('Worker invocation contract differs from audited v1 extraction')
    hashes[CONTRACT]=CONTRACT_SHA256
    return dict(configuration=scientific_configuration(old['configuration']),manifest=old['manifest'],
                source_hashes=hashes,julia_executable=old['julia_executable'])


def validate_inputs(root,manifest):
    for instance in manifest['instances']:
        if digest(root/instance['instance'])!=instance['file_sha256']:
            raise RuntimeError('Input checksum mismatch: '+instance['instance'])
        if instance.get('raw_snapshot') and digest(root/instance['raw_snapshot'])!=instance['raw_hash']:
            raise RuntimeError('Original raw input checksum mismatch: '+instance['raw_snapshot'])


def audit_results(output,jobs,c,root,read_toml,scientific_sha256=None):
    by_id={j['job_id']:j for j in jobs}
    solver=read_toml(root/c['execution']['solver_config'])
    julia=read_toml(root/'Manifest.toml')['julia_version']
    counts={}
    for file in sorted((output/'jobs').glob('*.json')):
        row=json.loads(file.read_text())
        job=by_id.get(file.stem)
        if job is None or any(row.get(k)!=job.get(k) for k in JOB_FIELDS):
            raise RuntimeError('Saved job identity/input mismatch: '+str(file))
        status=row.get('status')
        if not isinstance(status,str):
            raise RuntimeError('Missing saved termination status: '+str(file))
        counts[status]=counts.get(status,0)+1
        if row.get('attempted'):
            if not row.get('julia_version'):
                # Hard watchdog stops have no worker result. Their launch provenance
                # can be audited; they must not be given a missing solver certificate.
                opaque={'TIME_LIMIT','INTERRUPTED','WORKER_EXIT','INITIALIZATION_TIMEOUT',
                        'MEMORY_LIMIT','GLOBAL_MEMORY_LIMIT','SYSTEM_MEMORY_PRESSURE'}
                epoch=row.get('operational_epoch')
                origin=output/'operations'/f'{epoch}.json'
                if (status not in opaque or row.get('certified_optimal') or row.get('checkpoint_available') or
                    scientific_sha256 is None or row.get('scientific_protocol_sha256')!=scientific_sha256 or
                    not origin.exists()):
                    raise RuntimeError('Opaque stop has no verifiable launch provenance: '+str(file))
                operations=json.loads(origin.read_text())
                if object_hash(operations)!=epoch or scientific_configuration(operations['configuration'])!=scientific_configuration(c):
                    raise RuntimeError('Opaque stop launch configuration mismatch: '+str(file))
                raw=output/'attempts'/file.stem/f"{row.get('attempt',1):04d}"/'result.toml'
                if raw.exists():
                    raise RuntimeError('Opaque stop contradicts a saved worker result: '+str(file))
                continue
            if row.get('julia_version')!=julia or row.get('julia_threads')!=1 or row.get('blas_threads')!=1:
                raise RuntimeError('Saved Julia version/thread controls differ: '+str(file))
            if any(row.get('thread_environment',{}).get(k)!='1' for k in
                   ('JULIA_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')):
                raise RuntimeError('Saved computation-thread environment differs: '+str(file))
            if row['algorithm']!='irbb':
                expected=dict(solver['common'],**solver[row['solver_configuration']])
                expected['CPXPARAM_TimeLimit']=c['limits']['time_seconds']
                if row.get('cplex_parameters')!=expected or row.get('optimization_threads')!=1:
                    raise RuntimeError('Saved CPLEX parameters differ: '+str(file))
                if row.get('solver_version')!='22.1.1':
                    raise RuntimeError('Saved native solver version differs from campaign CPLEX 22.1.1: '+str(file))
        # Cross-check the worker artifact where one is available, without reevaluating policies.
        if row.get('attempt') is not None:
            raw=output/'attempts'/file.stem/f"{row['attempt']:04d}"/'result.toml'
            if raw.exists():
                for key,value in read_toml(raw).items():
                    if key in ('status','termination_reason','certified_optimal'):
                        continue  # The parent can impose a time/memory termination status.
                    if row.get(key)!=value:
                        raise RuntimeError(f'Saved result/worker artifact mismatch: {file}, field={key}')
    return counts


def inventory(output):
    # Existing metadata and attempts retain their bytes as well as their paths.
    return {str(p.relative_to(output)):digest(p) for p in sorted(output.rglob('*'))
            if p.is_file() and p.name!='.scheduler.lock' and
            not any(part in ('migrations','protocol_history','operations') for part in p.relative_to(output).parts)}


def verify_legacy_results(output,baseline):
    origin=baseline.get('migration')
    if not origin:
        return
    receipt=output/origin['receipt']
    if digest(receipt)!=origin['receipt_sha256']:
        raise RuntimeError('Migration receipt checksum mismatch')
    recorded=json.loads(receipt.read_text())
    archive=output/'protocol_history'/origin['legacy_protocol_sha256']/'protocol.json'
    if digest(archive)!=origin['legacy_protocol_sha256']:
        raise RuntimeError('Original protocol archive checksum mismatch')
    verify_preserved(output,recorded['protected_artifacts'])


def verify_preserved(output,index,exclude_protocol=False):
    for name,expected in index.items():
        if exclude_protocol and name=='protocol.json':
            continue
        if not (output/name).is_file() or digest(output/name)!=expected:
            raise RuntimeError('Artifact changed during migration: '+name)


def protected_artifacts(output,before):
    reusable={p.stem for p in (output/'jobs').glob('*.json') if json.loads(p.read_text())['status']
              not in ('INTERRUPTED','ERROR','WORKER_EXIT','INITIALIZATION_TIMEOUT','VALIDATION_TIMEOUT')}
    return {name:h for name,h in before.items() if name=='environment.json' or
        (name.startswith('jobs/') and Path(name).stem in reusable) or
        (name.startswith('attempts/') and Path(name).parts[1] in reusable)}


def verify_operational_receipts(output):
    for path in (output/'operations').glob('*.migration.json'):
        pointer=json.loads(path.read_text())
        receipt=output/pointer['receipt']
        if digest(receipt)!=pointer['receipt_sha256']:
            raise RuntimeError('Operational migration receipt checksum mismatch')
        saved=json.loads(receipt.read_text())
        if saved['operational_epoch']!=path.name.removesuffix('.migration.json'):
            raise RuntimeError('Operational migration epoch mismatch')
        archive=output/'protocol_history'/saved['original_protocol_sha256']/'protocol.json'
        if digest(archive)!=saved['original_protocol_sha256']:
            raise RuntimeError('Operational migration protocol archive checksum mismatch')
        verify_preserved(output,saved['protected_artifacts'])


def migrate_operational(output,original,current,jobs,c,root,write,read_toml,apply):
    """Stage a new operational epoch; retain v2 protocol and every result byte."""
    verify_operational_receipts(output)
    validate_inputs(root,current['scientific']['manifest'])
    counts=audit_results(output,jobs,c,root,read_toml,current['scientific_sha256'])
    summary=dict(already_migrated=True,scientific_sha256=current['scientific_sha256'],
                 operational_epoch=current['operational_sha256'],saved_records=sum(counts.values()),
                 statuses=counts,pending=len(jobs)-sum(counts.values()),applied=apply)
    pointer=output/'operations'/f"{current['operational_sha256']}.migration.json"
    if pointer.exists():
        return dict(summary,operational_epoch_already_staged=True)
    if not apply:
        return summary
    before=inventory(output)
    previous_sha=hashlib.sha256(original).hexdigest()
    history=output/'protocol_history'/previous_sha
    history.mkdir(parents=True,exist_ok=True)
    backup=history/'protocol.json'
    if backup.exists() and backup.read_bytes()!=original:
        raise RuntimeError('Operational protocol archive differs from original')
    if not backup.exists():
        with backup.open('xb') as f:
            f.write(original)
            f.flush()
            os.fsync(f.fileno())
    folder=output/'migrations'/'operational'/current['operational_sha256']
    receipt=dict(schema='phase4-extended-operational-transition-v1',
        original_protocol_sha256=previous_sha,operational_epoch=current['operational_sha256'],
        scientific_sha256=current['scientific_sha256'],applied_unix_time=time.time(),
        saved_records=sum(counts.values()),statuses=counts,artifacts_before=before,
        protected_artifacts=protected_artifacts(output,before))
    verify_preserved(output,before)
    write(folder/'receipt.json',receipt)
    write(output/'operations'/f"{current['operational_sha256']}.json",current['operational'])
    write(pointer,dict(receipt=str((folder/'receipt.json').relative_to(output)),
                       receipt_sha256=digest(folder/'receipt.json')))
    verify_preserved(output,before)  # The root v2 protocol remains byte-identical too.
    return summary


def migrate(output,current,jobs,c,root,write,read_toml,is_live,apply=False):
    """Explicit, locked, idempotent migration. Default is read-only audit."""
    check_fingerprint(current)
    if not output.is_dir():
        raise RuntimeError('No existing campaign directory to migrate')
    with (output/'.scheduler.lock').open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('A scheduler is active; migration requires an idle campaign')
        if any(is_live(p) for p in (output/'attempts').glob('*/*/running.json')):
            raise RuntimeError('Live worker detected; migration cannot run alongside optimization')
        path=output/'protocol.json'
        original=path.read_bytes()
        old=json.loads(original)
        if old.get('schema')==SCHEMA:
            check_fingerprint(old)
            if old['scientific']!=current['scientific']:
                raise RuntimeError('Scientific protocol changed after migration')
            verify_legacy_results(output,old)
            return migrate_operational(output,original,current,jobs,c,root,write,read_toml,apply)
        if legacy_projection(old,current,root)!=current['scientific']:
            raise RuntimeError('Scientific incompatibility: inputs, sources, solver, tolerances, warmup, threads or time limit changed')
        validate_inputs(root,current['scientific']['manifest'])
        counts=audit_results(output,jobs,c,root,read_toml)
        before=inventory(output)
        previous_sha=hashlib.sha256(original).hexdigest()
        receipt=dict(schema='phase4-extended-migration-v1-to-v2',legacy_protocol_sha256=previous_sha,
                     scientific_sha256=current['scientific_sha256'],operational_epoch=current['operational_sha256'],
                     saved_records=sum(counts.values()),statuses=counts,pending=len(jobs)-sum(counts.values()),
                     artifacts_before=before,old_protocol=old,
                     audit='Exact input/algorithm/worker/environment/solver/tolerance/time-control compatibility; '
                           'audited scheduler-only change and extraction of identical worker invocation contract.',
                     applied=apply)
        receipt['protected_artifacts']=protected_artifacts(output,before)
        if not apply:
            return {k:v for k,v in receipt.items() if k not in ('artifacts_before','old_protocol','protected_artifacts')}
        folder=output/'migrations'/previous_sha
        receipt['applied_unix_time']=time.time()
        # Archive bytes first. No completed record or environment file is rewritten.
        history=output/'protocol_history'/previous_sha
        history.mkdir(parents=True,exist_ok=True)
        backup=history/'protocol.json'
        if backup.exists() and backup.read_bytes()!=original:
            raise RuntimeError('Legacy protocol archive already exists with different bytes')
        if not backup.exists():
            with backup.open('xb') as f:
                f.write(original)
                f.flush()
                os.fsync(f.fileno())
        verify_preserved(output,before)
        write(folder/'receipt.json',receipt)
        epoch=output/'operations'/f"{current['operational_sha256']}.json"
        write(epoch,current['operational'])
        migrated=dict(current,migration=dict(legacy_protocol_sha256=previous_sha,
                                            receipt=str((folder/'receipt.json').relative_to(output)),
                                            receipt_sha256=digest(folder/'receipt.json')))
        write(path,migrated)  # Last commit point; a prior interruption can be safely retried.
        verify_preserved(output,before,exclude_protocol=True)
        if digest(backup)!=previous_sha:
            raise RuntimeError('Legacy protocol archive checksum mismatch')
        return {k:v for k,v in receipt.items() if k not in ('artifacts_before','old_protocol','protected_artifacts')}
