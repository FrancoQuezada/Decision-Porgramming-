#!/usr/bin/env python3
"""Sequential campaign controller; optimization remains Julia/CPLEX.
RSS is sampled every 20 ms. No methods run concurrently. A killed exact solver
has no fabricated checkpoint or optimality certificate. Supports safe resumption.
"""
import argparse,csv,os,select,subprocess,time,json,hashlib
from pathlib import Path
import toml
ROOT=Path(__file__).resolve().parents[4]
DATA=ROOT/'experiments/phase4'
OUT=ROOT/'experiments/results/phase4'
p=argparse.ArgumentParser()
p.add_argument('--mode',choices=['pilot','main','repeat'],default='pilot')
p.add_argument('--seconds',type=float,default=10.)
p.add_argument('--max-vars',type=int,default=100000)
p.add_argument('--max-terms',type=int,default=2000000)
p.add_argument('--rss-mib',type=int,default=2048)
p.add_argument('--limit',type=int,default=0)
a=p.parse_args()
OUT.mkdir(parents=True,exist_ok=True)
cases=list(csv.DictReader((DATA/'cases.csv').open()))
# Pilot spans sizes and state spaces. Main A retains all 50 supplied seeds;
# B has 5 independently generated seeds in each of 5 profiles.
if a.mode=='pilot':
    cases=[c for c in cases if int(c['tests'])<=8 and int(c['seed_index'])==1 and c['profile'] in ('original','standard','two_state','four_state')]
if a.mode=='repeat':
    cases=[c for c in cases if int(c['seed_index'])<=3 and int(c['tests'])<=4 and c['profile'] in ('original','standard','accurate')]
cases.sort(key=lambda c:(int(c['tests']),c['campaign'],c['profile'],int(c['seed_index'])))
jobs=[]
for c in cases:
    algs=['original','corrected','irbb'] if c['campaign']=='A' else ['corrected','irbb']
    if c['campaign']=='B' and int(c['seed_index'])==1: algs+=['original']
    if int(c['tests'])<=3: algs+=['independent','enumeration']
    for alg in algs:
        reps=(2,3) if a.mode=='repeat' else (1,)
        for rep in reps:
            job=dict(c,algorithm=alg,repetition=rep,mode=a.mode,role='measured')
            job['run_id']=f"{a.mode}_{c['id']}_{alg}_r{rep}"
            jobs.append(job)
# Algorithm blocks use separate process lifetimes so CPLEX model memory cannot
# become the subsequent IRBB baseline. Workers remain serial, not concurrent.
order=['original','corrected','irbb','independent','enumeration']
if a.mode=='repeat':order.reverse()
if a.mode!='pilot':jobs.sort(key=lambda j:(order.index(j['algorithm']),int(j['tests']),j['campaign'],j['profile'],int(j['seed_index']),j['repetition']))
if a.limit: jobs=jobs[:a.limit]
protocol=dict(vars(a),jobs=len(jobs),rss_sampling_ms=20,
    total_budget_scope='solve plus policy recovery; validation separately measured but also guarded',
    threads=1,run_order='algorithm blocks, ascending size; separate worker lifetimes per algorithm' if a.mode!='pilot' else 'size blocks, mixed algorithms',warmup='tiny all methods at worker startup, then one matching-dimension solve per algorithm/size/state/report tuple')
protocol_file=OUT/f'{a.mode}_protocol.json'
prior_protocol=json.loads(protocol_file.read_text()) if protocol_file.exists() else protocol
# Older pilot metadata omitted this descriptive field; infer its unchanged order.
prior_protocol.setdefault('run_order',protocol['run_order'])
if prior_protocol!=protocol:
    raise RuntimeError('Protocol changed: use a separate output directory, never reuse incompatible runs')
protocol_file.write_text(json.dumps(protocol,indent=2))
proc=None;log=None;buffer=b'';warmed=set();startup_count=0
params=dict(time_limit=a.seconds,rss_limit_mib=a.rss_mib,max_variables=a.max_vars,max_matrix_terms=a.max_terms)
def guard(c,alg):
    m=int(c['tests']);ns=int(c['states']);nr=int(c['reports'])
    if alg in ('original','corrected'):
        r=ns if alg=='original' else nr+1
        variables=2*(2*r)**m+2*r**m+2*m
        terms=2*r**(2*m)+(m+1)*2*(2*r)**m if alg=='original' else (m+2)*2*(2*r)**m
        if alg=='original' and nr+1<ns:return 'UNSUPPORTED_ORIGINAL_REPORT_AXIS'
        if variables>a.max_vars or terms>a.max_terms:return 'MODEL_SIZE_GUARD'
    return None

def stop():
    global proc,log,buffer
    if proc is not None:
        if proc.poll() is None:proc.kill()
        proc.wait();proc=None
    if log:log.close();log=None
    buffer=b''

def start():
    global proc,log,buffer,startup_count
    startup_count+=1
    env=dict(os.environ,JULIA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    log=(OUT/f'{a.mode}_worker_{startup_count}.log').open('ab')
    proc=subprocess.Popen(['julia','--project=environments/cplex','problems/oil_wildcatter/scripts/phase4/worker.jl'],cwd=ROOT,
        env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,bufsize=0)
    deadline=time.monotonic()+180
    while time.monotonic()<deadline:
        for line in lines(.05):
            if line=='READY':return
        if proc.poll() is not None:raise RuntimeError('worker startup failed; inspect log')
    stop();raise RuntimeError('worker startup timeout')

def lines(wait):
    global buffer
    result=[]
    if select.select([proc.stdout],[],[],wait)[0]:
        chunk=os.read(proc.stdout.fileno(),65536);buffer+=chunk
        while b'\n' in buffer:
            line,buffer=buffer.split(b'\n',1);result.append(line.decode(errors='replace'))
    return result

def rss():
    try:
        for line in Path(f'/proc/{proc.pid}/status').read_text().splitlines():
            if line.startswith('VmRSS:'):return int(line.split()[1])*1024
    except FileNotFoundError: pass
    return 0

def run(job):
    global proc
    file=OUT/'runs'/f"{job['run_id']}.toml"
    if file.exists():
        existing=toml.load(file)
        if any(existing.get(k)!=v for k,v in params.items()):raise RuntimeError('Incompatible cached run '+str(file))
        return existing
    row=dict(job,**params)
    g=guard(job,job['algorithm'])
    if g:row['status']=g
    else:
        if proc is None:start()
        baseline=rss();peak=baseline;starttime=None;ended=False;reason=None
        command='\t'.join([job['run_id'],job['algorithm'],job['instance'],str(a.seconds),str(file),job['role']])+'\n'
        proc.stdin.write(command.encode());proc.stdin.flush()
        loading=time.monotonic()
        while True:
            for line in lines(.02):
                if line.startswith('START\t'):starttime=time.monotonic();baseline=rss();peak=baseline
                elif line.startswith('END\t'):ended=True
                elif line.startswith('DONE\t'):
                    result=toml.load(file);row.update(result)
                    row['sampled_peak_rss_bytes']=peak;row['baseline_rss_bytes']=baseline
                    row['sampled_rss_increase_bytes']=max(0,peak-baseline)
                    break
            else:
                peak=max(peak,rss())
                if proc.poll() is not None:reason='WORKER_EXIT';break
                if starttime and not ended and time.monotonic()-starttime>a.seconds:
                    reason='WALL_TIME_LIMIT';break
                if peak>a.rss_mib*1024**2:reason='RSS_LIMIT';break
                if not starttime and time.monotonic()-loading>60:reason='INPUT_LOAD_TIMEOUT';break
                continue
            break
        if reason:
            row.update(status=reason,sampled_peak_rss_bytes=peak,baseline_rss_bytes=baseline,
                observed_wall=time.monotonic()-(starttime or loading),policy_complete=False,
                checkpoint_available=False)
            stop()
    file.parent.mkdir(parents=True,exist_ok=True)
    tmp=file.with_suffix('.tmp');tmp.write_text(toml.dumps(row));tmp.replace(file)
    return row

try:
    previous_algorithm=None
    for index,job in enumerate(jobs):
        if a.mode!='pilot' and job['algorithm']!=previous_algorithm:
            stop();warmed.clear();previous_algorithm=job['algorithm']
        key=(job['algorithm'],job['tests'],job['states'],job['reports'])
        if key not in warmed and not guard(job,job['algorithm']):
            warm=dict(job,run_id=f"{a.mode}_warm_{job['id']}_{job['algorithm']}",role='warmup')
            run(warm);warmed.add(key)
        result=run(job)
        print(f"{index+1}/{len(jobs)} {job['run_id']} {result['status']} {result.get('elapsed','')} ",flush=True)
finally:stop()
