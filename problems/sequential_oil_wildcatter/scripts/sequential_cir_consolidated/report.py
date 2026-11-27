"""Read-only comparison inputs; atomic reports written only to the new campaign."""
import argparse
import fcntl
import importlib.util
import json
import math
import os
from pathlib import Path
from fractions import Fraction
import statistics

HERE=Path(__file__).resolve().parent
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(spec); spec.loader.exec_module(value); return value
B=module('consolidated_reporting_plan',HERE/'benchmark.py')
R=module('consolidated_report_helpers',B.ROOT/'problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/report.py')
CONFIGS=('cir_i_fi','cir_i_legacy','cir')
METRICS=('visited','expanded','pruned','maximum_depth','root_lower_bound','root_upper_bound',
    'incumbent_updates','bound_time','evaluation_time','warmup_seconds','compilation_seconds',
    'recompilation_seconds','worker_wall_seconds','peak_observed_rss_bytes','allocated_bytes',
    'cir_initial_state_time','cir_messages_recomputed','cir_messages_reused','cir_cache_hits',
    'cir_cache_misses','cir_cache_bytes','cir_update_time','cir_rollback_time','cir_lookup_time',
    'cir_key_time','cir_physical_evaluations_avoided')

def flatten(row,configuration):
    r=dict(row); r['configuration']=configuration
    for k,v in r.pop('cir',{}).items(): r['cir_'+k]=v
    r['algorithm_seconds']=r.get('elapsed')
    r['worker_wall_seconds']=r.get('process_wall_seconds')
    r['runtime_observed_or_censored']=r.get('elapsed',r.get('elapsed_censored_seconds'))
    return r

def equal_objective(a,b):
    try: return Fraction(a['objective_exact'].replace('//','/'))==Fraction(b['objective_exact'].replace('//','/'))
    except (KeyError,ValueError,AttributeError,ZeroDivisionError): return False

def consolidate(jobs,saved,history):
    # Result fields take precedence, while immutable identity is validated on load.
    records=[flatten({**j,**saved.get(j['job_id'],dict(status='NOT_RUN'))},'cir') for j in jobs]
    archived=[flatten(r,'cir_i_fi' if r['bound']=='full_information' else 'cir_i_legacy') for r in history]
    allrows=archived+records
    groups=[]
    for m in range(1,6):
        for configuration in CONFIGS:
            g=[r for r in allrows if r['tests']==m and r['configuration']==configuration]
            ok=[r for r in g if R.successful(r)]
            pending=sum(r['status'] in ('NOT_RUN','PENDING','RUNNING','INTERRUPTED') for r in g)
            timeouts=sum(r['status']=='TIME_LIMIT' for r in g)
            row=dict(M=m,configuration=configuration,instances=len(g),optimal=len(ok),timeouts=timeouts,
                missing=pending,failures=len(g)-len(ok)-pending-timeouts,
                observed_runtime_count=len(R.values(g,'runtime_observed_or_censored')),
                mean_runtime_all_observed=R.avg(g,'runtime_observed_or_censored'),
                median_runtime_all_observed=R.med(g,'runtime_observed_or_censored'),
                mean_runtime_optimal=R.avg(ok,'algorithm_seconds'),median_runtime_optimal=R.med(ok,'algorithm_seconds'),
                mean_peak_rss_bytes=R.avg(g,'peak_observed_rss_bytes'),median_peak_rss_bytes=R.med(g,'peak_observed_rss_bytes'))
            for key in METRICS:
                row['mean_'+key]=R.avg(g,key)
            groups.append(row)
    pairs=[]
    for new in records:
        old={r['configuration']:r for r in archived if r['instance_id']==new['instance_id']}
        p=dict(instance_id=new['instance_id'],M=new['tests'],seed=new['seed'],instance_hash=new['instance_hash'])
        for name,row in [('cir',new)]+list(old.items()):
            for key in ('status','certified_optimal','objective_exact','algorithm_seconds','runtime_observed_or_censored')+METRICS:
                p[name+'_'+key]=row.get(key)
        for name in CONFIGS[:2]:
            prior=old.get(name,{})
            good=R.successful(new) and R.successful(prior) and equal_objective(new,prior)
            p[name+'_comparable']=good
            p[name+'_exclusion']=None if good else 'two certified OPTIMAL results with equal exact objective required'
            p[name+'_speedup']=None
            if good and R.number(prior.get('algorithm_seconds')) and R.number(new.get('algorithm_seconds')) and min(prior['algorithm_seconds'],new['algorithm_seconds'])>0:
                p[name+'_speedup']=prior['algorithm_seconds']/new['algorithm_seconds']
            same=[]
            for key in ('visited','expanded','pruned'):
                a=prior.get(key); b=new.get(key)
                known=R.number(a) and R.number(b)
                p[name+'_'+key+'_delta_cir_minus_history']=b-a if known else None
                same.append(a==b if known else None)
            p[name+'_tree_counts_equal']=all(same) if good and all(v is not None for v in same) else None
        pairs.append(p)
    speedups=[]; trees=[]
    for m in range(1,6):
        g=[p for p in pairs if p['M']==m]
        for name in CONFIGS[:2]:
            speeds=R.values(g,name+'_speedup')
            speedups.append(dict(M=m,history_configuration=name,pairs=len(g),valid_pairs=len(speeds),
                excluded=len(g)-len(speeds),geometric_mean_speedup=math.exp(statistics.mean(math.log(v) for v in speeds)) if speeds else None))
            equal=[p[name+'_tree_counts_equal'] for p in g]
            trees.append(dict(M=m,history_configuration=name,pairs=len(g),equal=sum(v is True for v in equal),
                different=sum(v is False for v in equal),unavailable=sum(v is None for v in equal)))
    return records,allrows,groups,pairs,speedups,trees

def report(output=B.DEFAULT):
    output=output.resolve(); c,chosen,jobs,history,m=B.load(output)
    if json.loads((output/'protocol.json').read_text())['scientific']!=B.current_protocol(c,chosen,m['history_files'])['scientific']:
        raise ValueError('scientific protocol changed')
    with (output/'.report.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        records,allrows,groups,pairs,speedups,trees=consolidate(jobs,B.scheduler.read_results(output),history)
        outputs={name:R.csv_text(rows) for name,rows in (
            ('consolidated_results.csv',records),('comparison_results.csv',allrows),('summary_by_M.csv',groups),
            ('paired_comparison.csv',pairs),('paired_speedups_by_M.csv',speedups),('search_tree_equivalence.csv',trees))}
        note=('Only 25 consolidated CIR jobs are new; 50 historical CIR-I records are read from immutable snapshots. '
            'Optimal runtime means exclude unsuccessful jobs; all-observed means retain available censored durations and show their counts. '
            'Speedups require certified optimality and equal exact objectives. Blank metrics are unavailable, not zero. '
            'Search-tree equality checks visited/expanded/pruned totals; equal totals alone do not prove identical traversal. '
            'Interrupted runs are not comparable complete trees. Initialization is unavailable in historical instrumentation when absent. '
            'Algorithm elapsed includes compilation remaining after warmup; worker wall time includes startup and validation. '
            'Historical concurrency, compilation, ordering and machine load confound causal attribution of runtime differences. '
            'Message counts differ by design (U/L versus U/L/C); retained positions are not dictionary hits or time saved. '
            'Allocations are not RSS, and historical RSS covers the process lifetime, including compilation.')
        md=['# Consolidated Sequential CIR versus historical CIR-I','',note,'']; tex=['% '+note,'']
        tables=(
            ('Table 1: Runtime and optimality',groups,['M','configuration','optimal','timeouts','failures','missing','mean_runtime_optimal','median_runtime_optimal','mean_runtime_all_observed','mean_peak_rss_bytes','median_peak_rss_bytes']),
            ('Table 2: Paired speedups',speedups,['M','history_configuration','valid_pairs','excluded','geometric_mean_speedup']),
            ('Table 3: Search-tree counts',trees,['M','history_configuration','pairs','equal','different','unavailable']),
            ('Table 4: Computational overhead',groups,['M','configuration','mean_bound_time','mean_evaluation_time','mean_cir_initial_state_time','mean_compilation_seconds','mean_cir_messages_recomputed','mean_cir_messages_reused','mean_cir_cache_hits','mean_cir_cache_misses']),
        )
        for title,rows,cols in tables:
            a,b=R.tables(rows,cols); md.extend(['## '+title,'',a,'']); tex.extend(['% '+title,b,''])
        outputs['summary.md']='\n'.join(md); outputs['summary.tex']='\n'.join(tex)
        for name,content in outputs.items():
            tmp=output/(name+f'.{os.getpid()}.tmp'); tmp.write_text(content); os.replace(tmp,output/name)
        B.scheduler.atomic_json(output/'report_manifest.json',dict(jobs=len(records),
            terminal=B.D.terminal_complete(jobs,{r['job_id']:r for r in records}),
            files={name:B.digest(output/name) for name in outputs}))
    print('Consolidated reports: '+str(output)); return output

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('output',nargs='?',type=Path,default=B.DEFAULT)
    report(p.parse_args().output)
