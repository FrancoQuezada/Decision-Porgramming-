#!/usr/bin/env python3
"""Aggregate archived Julia runs without treating guards/timeouts as solved."""
import csv,json,math,statistics as st,sys,platform,importlib.metadata
from collections import defaultdict,Counter
from pathlib import Path
import toml
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[4];OUT=ROOT/'experiments/results/phase4'
FIG=ROOT/'docs/figures/phase4';FIG.mkdir(parents=True,exist_ok=True)
rows=[]
for file in sorted((OUT/'runs').glob('*.toml')):
    r=toml.load(file);r.pop('policy',None);
    if r.get('algorithm') in ('original','corrected') and 'tests' in r:
        m=int(r['tests']);n=int(r['states']) if r['algorithm']=='original' else int(r['reports'])+1
        r['predicted_variables']=2*(2*n)**m+2*n**m+2*m
        r['predicted_constraints']=4*n**m+3*m
        r['estimated_matrix_summands']=2*n**(2*m)+(m+1)*2*(2*n)**m if r['algorithm']=='original' else (m+2)*2*(2*n)**m
    r['artifact']=str(file.relative_to(ROOT));rows.append(r)
cols=sorted(set().union(*(r.keys() for r in rows)))
with (OUT/'runs.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
main=[r for r in rows if r.get('mode')=='main' and r.get('role')=='measured']
optimal=lambda r:r.get('status') in ('OPTIMAL','optimal_exact')
steady=lambda r:optimal(r) and r.get('compilation_time',0.)+r.get('recompilation_time',0.)<=1e-6
close=lambda a,b:abs(a-b)<=max(1e-7,1e-9*max(abs(a),abs(b)))
lookup={(r['id'],r['algorithm']):r for r in main}
checks=[];original=[];bad=[]
for r in main:
    if optimal(r) and r['algorithm']!='original':
        if not r.get('policy_complete') or not r.get('objective_policy_consistent'):bad.append(r['run_id'])
    if r['algorithm']=='irbb' and optimal(r):
        for alg in ('corrected','independent','enumeration'):
            other=lookup.get((r['id'],alg))
            if other and optimal(other):
                item=dict(id=r['id'],campaign=r['campaign'],tests=int(r['tests']),algorithm=alg,
                    absolute_difference=abs(r['value']-other['value']),agree=close(r['value'],other['value']),
                    exact_policy_agree=r.get('policy_value_exact')==other.get('policy_value_exact'))
                checks.append(item)
                if not item['agree']:bad.append(other['run_id'])
        other=lookup.get((r['id'],'original'))
        if other and optimal(other):original.append(dict(id=r['id'],campaign=r['campaign'],tests=int(r['tests']),
            difference=other['value']-r['value'],agree=close(r['value'],other['value']),
            policy_complete=other.get('policy_complete',False),consistent=other.get('objective_policy_consistent',False)))
if checks:
    with (OUT/'agreement.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(checks[0]));w.writeheader();w.writerows(checks)
if original:
    with (OUT/'original_discrepancies.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(original[0]));w.writeheader();w.writerows(original)
groups=defaultdict(list)
for r in main:groups[(r['campaign'],r['algorithm'],int(r['tests']))].append(r)
summary=[]
def median(values):return st.median(values) if values else None
for (campaign,alg,m),rs in sorted(groups.items()):
    solved=[r for r in rs if optimal(r)]
    s=dict(campaign=campaign,algorithm=alg,tests=m,planned=len(rs),optimal=len(solved),statuses=dict(Counter(r['status'] for r in rs)))
    s['timing_n']=sum(steady(r) for r in solved)
    s['cold_timing_exclusions']=sum(not steady(r) for r in solved)
    for field in ('elapsed','sampled_peak_rss_bytes','allocated_bytes','preprocessing_time','build_time','solve_time',
            'visited','pruned','evaluations','cache_hits','evaluation_time','bound_time','compilation_time'):
        values=[r[field] for r in solved if field in r and steady(r)]
        s[field+'_median']=median(values)
        if field=='elapsed' and len(values)>=2:
            q=st.quantiles(values,n=4,method='inclusive');s['elapsed_q1']=q[0];s['elapsed_q3']=q[2]
    summary.append(s)
repeat_groups=defaultdict(list)
for r in rows:
    if r.get('role')=='measured' and r.get('mode') in ('main','repeat') and steady(r):
        if int(r.get('tests',100))<=4 and int(r.get('seed_index',100))<=3 and r.get('profile') in ('original','standard','accurate'):
            repeat_groups[(r['id'],r['algorithm'])].append(r['elapsed'])
repeats=[]
for (id,alg),times in sorted(repeat_groups.items()):
    if len(times)>=3:
        q=st.quantiles(times,n=4,method='inclusive')
        repeats.append(dict(id=id,algorithm=alg,n=len(times),median=st.median(times),minimum=min(times),maximum=max(times),q1=q[0],q3=q[2]))
if repeats:
    with (OUT/'repeated_timings.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(repeats[0]));w.writeheader();w.writerows(repeats)
report=dict(main_rows=len(main),all_rows=len(rows),status_counts=dict(Counter(r['status'] for r in main)),
    comparisons=len(checks),disagreements=bad,agreement_by_campaign_algorithm={
        f'{c}_{alg}':sum(x['campaign']==c and x['algorithm']==alg for x in checks)
        for c in ('A','B') for alg in ('corrected','independent','enumeration')},
    original={c:dict(compared=sum(x['campaign']==c for x in original),
        nominal_agreement=sum(x['campaign']==c and x['agree'] for x in original),
        complete_policy=sum(x['campaign']==c and x['policy_complete'] for x in original),
        objective_policy_consistent=sum(x['campaign']==c and x['consistent'] for x in original)) for c in ('A','B')},
    summary=summary,repeated_instances=len(repeats),
    cold_measurements=[r['run_id'] for r in main if optimal(r) and not steady(r)],
    analysis_environment=dict(python=sys.version,platform=platform.platform(),
        toml=importlib.metadata.version('toml'),matplotlib=matplotlib.__version__))
(OUT/'summary.json').write_text(json.dumps(report,indent=2))
labels={'original':'Original RDP (nominal model)','corrected':'Corrected RDP / CPLEX','irbb':'IR-B&B (exact rational)'}
colors={'original':'#8b5a2b','corrected':'#c23b22','irbb':'#147d92'}
for name,field,ylabel in [('runtime','elapsed_median','Median completed runtime (s)'),
        ('memory','sampled_peak_rss_bytes_median','Median sampled process RSS (MiB)')]:
    fig,axes=plt.subplots(1,2,figsize=(10,3.7),constrained_layout=True)
    for ax,c in zip(axes,('A','B')):
        for alg in ('original','corrected','irbb'):
            ss=[s for s in summary if s['campaign']==c and s['algorithm']==alg and s[field] is not None]
            scale=1024**2 if name=='memory' else 1
            ax.plot([s['tests'] for s in ss],[s[field]/scale for s in ss],marker='o',label=labels[alg],color=colors[alg])
        ax.set(title=f'Campaign {c}',xlabel='Number of tests',ylabel=ylabel,yscale='log');ax.grid(alpha=.2)
    axes[0].legend(fontsize=7);fig.savefig(FIG/f'{name}.png',dpi=170);fig.savefig(FIG/f'{name}.pdf');plt.close(fig)
fig,axes=plt.subplots(1,2,figsize=(10,3.6),constrained_layout=True)
for ax,c in zip(axes,('A','B')):
    for alg in ('original','corrected','irbb'):
        ss=[s for s in summary if s['campaign']==c and s['algorithm']==alg]
        ax.plot([s['tests'] for s in ss],[s['optimal']/s['planned'] for s in ss],marker='o',label=labels[alg],color=colors[alg])
    ax.set(title=f'Campaign {c}: guards included in denominator',xlabel='Number of tests',ylabel='Fraction with optimal solver status',ylim=(-.05,1.05));ax.grid(alpha=.2)
axes[0].legend(fontsize=7);fig.savefig(FIG/'coverage.png',dpi=170);fig.savefig(FIG/'coverage.pdf');plt.close(fig)
fig,axes=plt.subplots(1,3,figsize=(12,3.5),constrained_layout=True)
for profile in ('original','standard','expensive','accurate','two_state','four_state'):
    rs=[r for r in main if r['algorithm']=='irbb' and r['profile']==profile and steady(r)]
    for ax,metric in zip(axes,('visited','evaluations','cache_hits')):
        ms=sorted(set(int(r['tests']) for r in rs))
        ys=[median([r[metric] for r in rs if int(r['tests'])==m]) for m in ms]
        ax.plot(ms,ys,marker='.',label=profile)
        ax.set(xlabel='Number of tests',ylabel=metric,yscale='symlog');ax.grid(alpha=.2)
axes[0].legend(fontsize=7);fig.savefig(FIG/'search.png',dpi=170);fig.savefig(FIG/'search.pdf');plt.close(fig)
# Keep state/report regimes separate so survivor medians do not masquerade as
# a scaling curve for a fixed problem family.
fig,axes=plt.subplots(1,5,figsize=(15,3.4),constrained_layout=True)
for ax,profile in zip(axes,('standard','expensive','accurate','two_state','four_state')):
    for alg in ('corrected','irbb'):
        rs=[r for r in main if r['campaign']=='B' and r['profile']==profile and r['algorithm']==alg and steady(r)]
        ms=sorted(set(int(r['tests']) for r in rs))
        ax.plot(ms,[median([r['elapsed'] for r in rs if int(r['tests'])==m]) for m in ms],marker='o',color=colors[alg],label=labels[alg])
    ax.set(title=profile,xlabel='Number of tests',ylabel='Median completed time (s)',yscale='log');ax.grid(alpha=.2)
axes[0].legend(fontsize=7);fig.savefig(FIG/'profile_runtime.png',dpi=170);fig.savefig(FIG/'profile_runtime.pdf');plt.close(fig)
print(json.dumps({k:v for k,v in report.items() if k not in ('summary',)},indent=2))
if bad:raise SystemExit('Scientific validation failures: '+str(bad))
