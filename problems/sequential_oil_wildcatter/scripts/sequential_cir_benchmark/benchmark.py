"""Prepare only unless run/resume is explicitly requested on the CLI."""
import argparse
from collections import Counter
import importlib.util
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('cir_informative_base',ROOT/'problems/sequential_oil_wildcatter/scripts/sequential_informative_cplex/benchmark.py')
B=importlib.util.module_from_spec(spec); spec.loader.exec_module(B)
scheduler=B.scheduler
SOURCE=ROOT/'experiments/results/sequential_informative_2026_11'
DEFAULT=ROOT/'experiments/results/sequential_cir_comparison/20261111_combined_cir_v1'
VARIANTS=('combined','combined_cir')
BOUNDS=('full_information','legacy_nonsequential')

def selection(source):
    chosen=B.selection(source)
    saved=scheduler.read_results(source/'execution')
    for instance in chosen:
        references={r['exact_reference_value'] for r in saved.values()
            if r.get('instance_hash')==instance['instance_hash'] and r.get('exact_reference_value')}
        if len(references)>1: raise ValueError('inconsistent archived references')
        if references: instance['reference_exact']=references.pop()
    if len({i['instance_id'] for i in chosen})!=25: raise ValueError('duplicate IDs')
    return chosen

def configuration(source,output):
    c=B.configuration(source,output)
    c['hardware']['max_concurrent_jobs']=12
    c['parallelism']=dict(small_max_jobs=12,medium_max_jobs=12,large_max_jobs=12)
    c['execution']['target_concurrent_jobs']=12
    return c

def jobs_for(chosen,c):
    jobs=[]
    for i in chosen:
        for variant in VARIANTS:
            for bound in BOUNDS:
                job=dict(i,variant=variant,bound=bound,algorithm='irbb',
                    method=f'{variant}_{bound}',solver_configuration='none',
                    job_id=f"{i['instance_id']}__{variant}__{bound}",
                    tier=scheduler.tier_of(i['tests']),estimated_memory_bytes=1024**3,
                    time_seconds=c['limits']['time_seconds'],progress_every=10000)
                job.update(scheduler.reservation_details(job,c)); jobs.append(job)
    if len(jobs)!=100 or len({j['job_id'] for j in jobs})!=100: raise ValueError('expected 100 unique jobs')
    return jobs

def consolidated_job(instance,c):
    """Future single-configuration adapter; does not alter existing 100-job plans."""
    job=dict(instance,variant='cir',algorithm='irbb',method='cir',solver_configuration='none',
        job_id=f"{instance['instance_id']}__cir",tier=scheduler.tier_of(instance['tests']),
        estimated_memory_bytes=1024**3,time_seconds=c['limits']['time_seconds'],progress_every=10000)
    job.update(scheduler.reservation_details(job,c))
    return job

def current_protocol(c,chosen):
    p=scheduler.fingerprint(c,{'instances':chosen})
    files=list(HERE.glob('*.py'))+list(HERE.glob('*.jl'))+[
        ROOT/'problems/sequential_oil_wildcatter/scripts/sequential_informative_cplex/Support.jl',
        ROOT/'problems/sequential_oil_wildcatter/scripts/sequential_informative_cplex/benchmark.py',ROOT/'problems/sequential_oil_wildcatter/scripts/benchmark_sequential_oil.jl']
    p['scientific']['source_hashes'].update({str(f.relative_to(ROOT)):B.digest(f) for f in files})
    p['scientific']['cir_comparison']=dict(variants=VARIANTS,bounds=BOUNDS,jobs=100,
        timing='algorithm including compilation remaining after warmup; worker wall time separate',
        reference='archived exact value when available; independent physical reevaluation')
    # JSON round-trip gives stable list/tuple representation for resume comparison.
    p=json.loads(json.dumps(p))
    p['scientific_sha256']=B.phase4_protocol.object_hash(p['scientific'])
    return p

def command_for_job(job,c,folder,root):
    scheduler.atomic_json(folder/'job.json',job)
    (folder/'job.toml').write_text(scheduler.toml.dumps(job))
    return [os.environ.get('DP_BENCHMARK_JULIA','julia'),'--project='+str(ROOT/'environments/cplex'),
        '--startup-file=no','--history-file=no','--threads=1','--gcthreads=1,0',str(HERE/'worker.jl'),str(folder)]

def prepare(output=DEFAULT,source=SOURCE):
    output=output.resolve(); source=source.resolve()
    if output.exists(): raise ValueError('campaign exists; use resume')
    chosen=selection(source); c=configuration(source,output); jobs=jobs_for(chosen,c)
    output.mkdir(parents=True)
    for name,data in [('configuration',c),('selection',chosen),('plan',jobs),('manifest',dict(
            schema='sequential-cir-comparison-v1',source=str(source),
            source_manifest_sha256=B.digest(source/'manifest.toml'),instances=chosen,jobs=jobs))]:
        scheduler.atomic_json(output/(name+'.json'),data)
    for name in ('jobs','logs'): (output/name).mkdir()
    scheduler.atomic_json(output/'logs/locations.json',dict(progress='../scheduler.jsonl',workers='../attempts/<job_id>/<attempt>/worker.log'))
    B.phase4_protocol.authorize_execution(output,current_protocol(c,chosen),scheduler.atomic_json)
    print(f'Prepared {len(chosen)} archived instances, {len(jobs)} jobs; no workers launched: {output}')

def load(output):
    output=output.resolve()
    c=json.loads((output/'configuration.json').read_text())
    chosen=json.loads((output/'selection.json').read_text())
    manifest=json.loads((output/'manifest.json').read_text()); source=Path(manifest['source'])
    if B.digest(source/'manifest.toml')!=manifest['source_manifest_sha256']: raise ValueError('source manifest changed')
    # Validate immutable inputs, without relying on mutable previous result records.
    original=B.selection(source)
    if [{k:v for k,v in i.items() if k!='reference_exact'} for i in chosen]!=original:
        raise ValueError('instance selection changed')
    jobs=jobs_for(chosen,c)
    if jobs!=json.loads((output/'plan.json').read_text()) or jobs!=manifest['jobs']:
        raise ValueError('saved plan changed')
    return c,chosen,jobs

def terminal_complete(jobs,saved):
    return all(j['job_id'] in saved and saved[j['job_id']]['status'] not in
        scheduler.RETRYABLE and saved[j['job_id']]['status'] not in ('NOT_RUN','RUNNING','PENDING') for j in jobs)

def consolidate_if_complete(output,jobs):
    if not terminal_complete(jobs,scheduler.read_results(output)): return False
    generate_report(output)
    return True

def generate_report(output):
    spec=importlib.util.spec_from_file_location('cir_comparison_report',HERE/'report.py')
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module.report(output)

def run(output=DEFAULT):
    output=output.resolve(); c,chosen,jobs=load(output)
    scheduler.command_for_job=command_for_job
    code=scheduler.execute_campaign(jobs,c,output,current_protocol(c,chosen))
    consolidate_if_complete(output,jobs)
    return code

def status(output=DEFAULT):
    c,chosen,jobs=load(output)
    states=scheduler.job_states(jobs,output); saved=scheduler.read_results(output)
    rss=0
    for marker in (output/'attempts').glob('*/*/running.json'):
        try:
            d=json.loads(marker.read_text())
            if scheduler.live_marker(marker):
                lines=Path(f"/proc/{d['pid']}/status").read_text().splitlines()
                rss+=next(int(line.split()[1])*1024 for line in lines if line.startswith('VmRSS:'))
        except (OSError,KeyError,StopIteration): pass
    print(json.dumps(dict(states,statuses=Counter(r['status'] for r in saved.values()),
        queued=states['pending']+states['interrupted'],active=states['running'],
        timed_out=sum(r['status']=='TIME_LIMIT' for r in saved.values()),
        active_rss_gib=rss/1024**3,mem_available_gib=scheduler.available_memory()/1024**3,
        memory_budget_gib=24,max_workers=c['hardware']['max_concurrent_jobs']),indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('prepare','run','resume','status'))
    parser.add_argument('output',nargs='?',type=Path,default=DEFAULT)
    parser.add_argument('--source',type=Path,default=SOURCE)
    a=parser.parse_args()
    if a.command=='prepare': prepare(a.output,a.source)
    elif a.command=='status': status(a.output)
    else: raise SystemExit(run(a.output))
