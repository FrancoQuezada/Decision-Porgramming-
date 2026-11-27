"""Prepare a bound-free 25-job CIR campaign. Workers run only via run/resume."""
import argparse
from collections import Counter
from fractions import Fraction
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('consolidated_cir_base',ROOT/'problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/benchmark.py')
D=importlib.util.module_from_spec(spec); spec.loader.exec_module(D)
scheduler=D.scheduler
SOURCE=D.SOURCE
HISTORY=D.DEFAULT
DEFAULT=ROOT/'experiments/results/sequential_cir_consolidated/20261112_v1'
BOUNDS=D.BOUNDS
digest=D.B.digest

def exact(v): return Fraction(str(v).replace('//','/'))

def historical_selection(source,history):
    chosen=D.selection(source)
    manifest=json.loads((history/'manifest.json').read_text())
    planned={j['job_id']:j for j in manifest['jobs']}
    rows=[]; files={}
    for name in ('manifest.json','protocol.json','configuration.json'):
        path=history/name; files[str(path.relative_to(ROOT))]=digest(path)
    for instance in chosen:
        references={exact(instance['reference_exact'])} if 'reference_exact' in instance else set()
        for bound in BOUNDS:
            job_id=f"{instance['instance_id']}__combined_cir__{bound}"
            job=planned[job_id]; path=history/'jobs'/(job_id+'.json')
            row=json.loads(path.read_text())
            for k in ('instance_id','seed','tests','instance_hash','file_sha256'):
                if job[k]!=instance[k] or row[k]!=instance[k]: raise ValueError('historical identity mismatch: '+job_id)
            if row['variant']!='combined_cir' or row['bound']!=bound: raise ValueError('wrong historical configuration')
            if row.get('certified_optimal') and row['status']=='OPTIMAL':
                references.add(exact(row['objective_exact']))
            files[str(path.relative_to(ROOT))]=digest(path); rows.append(row)
        if len(references)>1: raise ValueError('inconsistent exact references: '+instance['instance_id'])
        if references:
            value=references.pop(); instance['reference_exact']=f'{value.numerator}//{value.denominator}'
    if len(rows)!=50: raise ValueError('expected 50 archived CIR-I records')
    return chosen,rows,files

def jobs_for(chosen,c):
    jobs=[dict(D.consolidated_job(i,c),max_rows=100_000) for i in chosen]
    if len(jobs)!=25 or len({j['job_id'] for j in jobs})!=25: raise ValueError('expected 25 unique jobs')
    if any(j['variant']!='cir' or 'bound' in j for j in jobs): raise ValueError('CIR jobs must have no primary bound')
    return jobs

def current_protocol(c,chosen,history_files):
    p=D.current_protocol(c,chosen)
    p['scientific'].pop('cir_comparison')
    p['scientific']['cir_consolidated']=dict(variant='cir',jobs=25,max_rows=100_000,
        root_certificate=True,history_files=history_files)
    for f in list(HERE.glob('*.py'))+list(HERE.glob('*.jl'))+[ROOT/'problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/report.py']:
        p['scientific']['source_hashes'][str(f.relative_to(ROOT))]=digest(f)
    p['scientific_sha256']=D.B.phase4_protocol.object_hash(p['scientific'])
    return p

def command_for_job(job,c,folder,root):
    command=D.command_for_job(job,c,folder,root)
    command[-2]=str(HERE/'worker.jl')
    return command

def prepare(output=DEFAULT,source=SOURCE,history=HISTORY):
    output=output.resolve(); source=source.resolve(); history=history.resolve()
    if output.exists(): raise ValueError('output exists; use resume')
    chosen,archived,files=historical_selection(source,history)
    c=D.configuration(source,output); jobs=jobs_for(chosen,c)
    output.mkdir(parents=True)
    manifest=dict(schema='sequential-cir-consolidated-v1',source=str(source),history=str(history),
        source_manifest_sha256=digest(source/'manifest.toml'),history_files=files,
        instances=chosen,jobs=jobs,history_snapshot_sha256=D.B.phase4_protocol.object_hash(archived))
    for name,data in [('configuration',c),('selection',chosen),('plan',jobs),('manifest',manifest),('history',archived)]:
        scheduler.atomic_json(output/(name+'.json'),data)
    for name in ('jobs','logs','job_configurations'): (output/name).mkdir()
    for job in jobs: scheduler.atomic_json(output/'job_configurations'/(job['job_id']+'.json'),job)
    scheduler.atomic_json(output/'logs/locations.json',dict(progress='../scheduler.jsonl',workers='../attempts/<job_id>/<attempt>/worker.log'))
    D.B.phase4_protocol.authorize_execution(output,current_protocol(c,chosen,files),scheduler.atomic_json)
    print(f'Prepared {len(jobs)} pending CIR jobs and {len(archived)} read-only historical comparisons: {output}')

def load(output):
    output=output.resolve(); m=json.loads((output/'manifest.json').read_text())
    c=json.loads((output/'configuration.json').read_text()); chosen=json.loads((output/'selection.json').read_text())
    if digest(Path(m['source'])/'manifest.toml')!=m['source_manifest_sha256']: raise ValueError('original manifest changed')
    original=D.B.selection(Path(m['source']))
    if [{k:v for k,v in i.items() if k!='reference_exact'} for i in chosen]!=original: raise ValueError('instance identity changed')
    for path,sha in m['history_files'].items():
        if digest(ROOT/path)!=sha: raise ValueError('historical result changed: '+path)
    archived=json.loads((output/'history.json').read_text())
    if D.B.phase4_protocol.object_hash(archived)!=m['history_snapshot_sha256']: raise ValueError('historical snapshot changed')
    jobs=jobs_for(chosen,c)
    if chosen!=m['instances'] or jobs!=m['jobs'] or jobs!=json.loads((output/'plan.json').read_text()): raise ValueError('plan changed')
    for j in jobs:
        if json.loads((output/'job_configurations'/(j['job_id']+'.json')).read_text())!=j: raise ValueError('job configuration changed')
    return c,chosen,jobs,archived,m

def generate_report(output):
    spec=importlib.util.spec_from_file_location('consolidated_cir_report',HERE/'report.py')
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module.report(output)

def consolidate_if_complete(output,jobs):
    if not D.terminal_complete(jobs,scheduler.read_results(output)): return False
    generate_report(output); return True

def run(output=DEFAULT):
    output=output.resolve(); c,chosen,jobs,_,m=load(output)
    scheduler.command_for_job=command_for_job
    code=scheduler.execute_campaign(jobs,c,output,current_protocol(c,chosen,m['history_files']))
    consolidate_if_complete(output,jobs)
    return code

def status(output=DEFAULT):
    output=output.resolve(); c,_,jobs,_,_=load(output)
    states=scheduler.job_states(jobs,output); saved=scheduler.read_results(output)
    rss=0
    for marker in (output/'attempts').glob('*/*/running.json'):
        try:
            d=json.loads(marker.read_text())
            if scheduler.live_marker(marker):
                rss+=next(int(l.split()[1])*1024 for l in Path(f"/proc/{d['pid']}/status").read_text().splitlines() if l.startswith('VmRSS:'))
        except (OSError,KeyError,StopIteration): pass
    print(json.dumps(dict(states,statuses=Counter(r['status'] for r in saved.values()),
        queued=states['pending']+states['interrupted'],active=states['running'],
        timed_out=sum(r['status']=='TIME_LIMIT' for r in saved.values()),
        failures=sum(r['status'] not in ('OPTIMAL','TIME_LIMIT','INTERRUPTED') for r in saved.values()),
        active_rss_gib=rss/1024**3,mem_available_gib=scheduler.available_memory()/1024**3,
        max_workers=c['hardware']['max_concurrent_jobs'],memory_budget_gib=24),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('prepare','run','resume','status'))
    p.add_argument('output',nargs='?',type=Path,default=DEFAULT)
    p.add_argument('--source',type=Path,default=SOURCE); p.add_argument('--history',type=Path,default=HISTORY)
    a=p.parse_args()
    if a.command=='prepare': prepare(a.output,a.source,a.history)
    elif a.command=='status': status(a.output)
    else: raise SystemExit(run(a.output))
