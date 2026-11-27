"""Idempotent saved-record-only consolidation; no Julia or workers are invoked."""
import argparse
import csv
import fcntl
import importlib.util
import io
import json
import math
import os
from fractions import Fraction
from pathlib import Path
import statistics

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('cir_reporting_benchmark',HERE/'benchmark.py')
B=importlib.util.module_from_spec(spec); spec.loader.exec_module(B)

def successful(r): return r.get('status')=='OPTIMAL' and r.get('certified_optimal') is True
def number(v): return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
def values(rows,key): return [r[key] for r in rows if number(r.get(key))]
def avg(rows,key):
    v=values(rows,key); return statistics.mean(v) if v else None
def med(rows,key):
    v=values(rows,key); return statistics.median(v) if v else None

def consolidate(jobs,saved):
    records=[]
    for j in jobs:
        r=dict(j); r.update(saved.get(j['job_id'],dict(status='NOT_RUN')))
        for k,v in r.pop('cir',{}).items(): r['cir_'+k]=v
        r['algorithm_seconds']=r.get('elapsed')
        r['worker_wall_seconds']=r.get('process_wall_seconds')
        r['runtime_observed_or_censored']=r.get('elapsed',r.get('elapsed_censored_seconds'))
        try:
            gap=Fraction(str(r['root_upper_bound']).replace('//','/'))-Fraction(str(r['root_lower_bound']).replace('//','/'))
            r['root_gap_exact']=str(gap); r['root_gap']=float(gap)
        except (KeyError,ValueError,TypeError): pass
        records.append(r)
    groups=[]
    metrics=('visited','expanded','pruned','maximum_depth','peak_observed_rss_bytes',
        'bound_time','evaluation_time','incumbent_updates','pruned_by_primary_bound',
        'pruned_by_cost_bound','cir_pruned_by_cir','worker_wall_seconds','allocated_bytes',
        'root_gap','cir_messages_recomputed','cir_messages_reused','cir_cache_hits','cir_cache_misses')
    for m in range(1,6):
        for variant in B.VARIANTS:
            for bound in B.BOUNDS:
                g=[r for r in records if r['tests']==m and r['variant']==variant and r['bound']==bound]
                ok=[r for r in g if successful(r)]
                missing=sum(r['status'] in ('NOT_RUN','PENDING','RUNNING','INTERRUPTED') for r in g)
                timeout=sum(r['status']=='TIME_LIMIT' for r in g)
                row=dict(M=m,variant=variant,bound=bound,instances=len(g),optimal=len(ok),
                    timeouts=timeout,missing=missing,failures=len(g)-len(ok)-timeout-missing,
                    mean_runtime_optimal=avg(ok,'algorithm_seconds'),median_runtime_optimal=med(ok,'algorithm_seconds'),
                    mean_runtime_all_observed=avg(g,'runtime_observed_or_censored'),
                    median_nodes=med(g,'visited'))
                for k in metrics: row['mean_'+k]=avg(g,k)
                groups.append(row)
    pairs=[]
    for instance in dict.fromkeys(j['instance_id'] for j in jobs):
        for bound in B.BOUNDS:
            a,b=[next(r for r in records if r['instance_id']==instance and r['bound']==bound and r['variant']==v)
                for v in B.VARIANTS]
            comparable=successful(a) and successful(b) and a.get('objective_exact') is not None and a.get('objective_exact')==b.get('objective_exact')
            pair=dict(instance_id=instance,M=a['tests'],bound=bound,combined_status=a['status'],cir_status=b['status'],
                combined_seconds=a.get('algorithm_seconds'),cir_seconds=b.get('algorithm_seconds'),
                combined_nodes=a.get('visited'),cir_nodes=b.get('visited'),comparable=comparable,
                excluded_reason=None if comparable else 'requires two certified optimal results with equal exact objective',
                speedup=None,node_reduction_percent=None)
            if comparable:
                if number(pair['combined_seconds']) and number(pair['cir_seconds']) and pair['combined_seconds']>0 and pair['cir_seconds']>0:
                    pair['speedup']=pair['combined_seconds']/pair['cir_seconds']
                if number(pair['combined_nodes']) and number(pair['cir_nodes']) and pair['combined_nodes']>0:
                    pair['node_reduction_percent']=100*(pair['combined_nodes']-pair['cir_nodes'])/pair['combined_nodes']
            pair.update({k:v for k,v in b.items() if k.startswith('cir_')})
            pairs.append(pair)
    diagnostics=[]
    for g in groups:
        if g['variant']!='combined_cir': continue
        rows=[r for r in records if r['tests']==g['M'] and r['variant']=='combined_cir' and r['bound']==g['bound']]
        d=dict(M=g['M'],bound=g['bound'],instances=len(rows))
        for k in ('cir_messages_recomputed','cir_messages_reused','cir_cache_hits','cir_cache_misses',
                'cir_update_time','cir_rollback_time','cir_key_time','cir_lookup_time','bound_time',
                'cir_physical_evaluations_avoided','cir_arithmetic_operations'):
            v=values(rows,k); d['total_'+k]=sum(v) if v else None
        # Recomputed includes initialization; retained counters include terminals.
        # No per-update denominator is exposed: report missing rather than infer one.
        d['updated_fraction_of_potentially_affected']=None
        diagnostics.append(d)
    return records,groups,pairs,diagnostics

def csv_text(rows):
    out=io.StringIO(); fields=list(dict.fromkeys(k for r in rows for k in r))
    writer=csv.DictWriter(out,fieldnames=fields); writer.writeheader()
    for r in rows: writer.writerow({k:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for k,v in r.items()})
    return out.getvalue()

def display(v): return '--' if v is None else f'{v:.6g}' if isinstance(v,float) else str(v)
def escape(v):
    return display(v).replace('\\',r'\textbackslash{}').replace('_',r'\_').replace('%',r'\%').replace('&',r'\&').replace('#',r'\#')
def tables(rows,columns):
    md=['| '+' | '.join(columns)+' |','|'+'|'.join('---' for _ in columns)+'|']
    tex=[r'\begin{tabular}{'+'l'*len(columns)+'}',r'\hline',' & '.join(escape(c) for c in columns)+r' \\']
    for r in rows:
        md.append('| '+' | '.join(display(r.get(c)) for c in columns)+' |')
        tex.append(' & '.join(escape(r.get(c)) for c in columns)+r' \\')
    tex.extend([r'\hline',r'\end{tabular}'])
    return '\n'.join(md),'\n'.join(tex)

def report(output=B.DEFAULT):
    output=output.resolve(); c,chosen,jobs=B.load(output)
    baseline=json.loads((output/'protocol.json').read_text())
    if baseline['scientific']!=B.current_protocol(c,chosen)['scientific']: raise ValueError('scientific protocol changed')
    with (output/'.report.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        records,groups,pairs,diagnostics=consolidate(jobs,B.scheduler.read_results(output))
        contents={name:csv_text(rows) for name,rows in (
            ('consolidated_results.csv',records),('summary_by_M.csv',groups),
            ('paired_comparison.csv',pairs),('cir_diagnostics.csv',diagnostics))}
        speedups=[]
        for m in range(1,6):
            for bound in B.BOUNDS:
                g=[p for p in pairs if p['M']==m and p['bound']==bound]; v=values(g,'speedup')
                speedups.append(dict(M=m,bound=bound,pairs=len(g),valid_speedups=len(v),excluded=len(g)-len(v),
                    geometric_mean_speedup=math.exp(statistics.mean(math.log(x) for x in v)) if v else None))
        note=('Runtime means marked optimal use only certified OPTIMAL jobs; all-observed means retain available censored times. '
            'Missing values are unavailable, not zero. TIME_LIMIT never implies optimality. Speedups require paired certified '
            'successes with identical exact objectives; excluded pairs remain listed. Compilation remaining after warmup is '
            'included in algorithm time and separately recorded; worker wall time includes startup and validation. '
            'Message recomputation includes initialization; incremental retained positions and dictionary hits are separate. '
            'Updated/affected ratio is unavailable from existing instrumentation. Allocations are not peak RSS.')
        md=['# Combined IR-B&B versus Combined CIR-I','',note,'']; tex=['% '+note,'']
        for title,rows,cols in (
            ('Runtime and optimality (FI and Legacy)',groups,['M','variant','bound','instances','optimal','timeouts','failures','missing','mean_runtime_optimal','median_runtime_optimal']),
            ('Search and memory',groups,['M','variant','bound','mean_visited','median_nodes','mean_bound_time','mean_evaluation_time','mean_peak_observed_rss_bytes']),
            ('Paired speedups',speedups,['M','bound','pairs','valid_speedups','excluded','geometric_mean_speedup']),
            ('Incremental reuse and caching',diagnostics,['M','bound','total_cir_messages_recomputed','total_cir_messages_reused','total_cir_cache_hits','total_cir_cache_misses','total_cir_update_time','total_cir_rollback_time'])):
            m,t=tables(rows,cols); md.extend(['## '+title,'',m,'']); tex.extend(['% '+title,t,''])
        contents['summary.md']='\n'.join(md); contents['summary.tex']='\n'.join(tex)
        for name,content in contents.items():
            tmp=output/(name+f'.{os.getpid()}.tmp'); tmp.write_text(content); os.replace(tmp,output/name)
        # Completion marker is committed last, with hashes of every output.
        B.scheduler.atomic_json(output/'report_manifest.json',dict(jobs=len(records),terminal=B.terminal_complete(jobs,{r['job_id']:r for r in records}),
            files={name:B.B.digest(output/name) for name in contents}))
    print('Consolidated reports: '+str(output)); return output

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('output',nargs='?',type=Path,default=B.DEFAULT)
    report(parser.parse_args().output)
