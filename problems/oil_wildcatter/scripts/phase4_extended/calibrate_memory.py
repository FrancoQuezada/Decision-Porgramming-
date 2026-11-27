"""Summarize existing Phase-4 memory measurements. Never executes a solve."""
import csv
import hashlib
import json
from pathlib import Path
import statistics
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[4]


def legacy_calibration(root):
    source = root / 'experiments/results/phase4/runs.csv'
    with source.open() as f:
        rows = list(csv.DictReader(f))
    groups = []
    for algorithm in ('original', 'corrected', 'irbb'):
        for m in range(1, 9):
            selected = [r for r in rows if r['mode'] == 'main' and r['role'] == 'measured' and
                        r['algorithm'] == algorithm and r['tests'] == str(m) and
                        r['profile'] in ('original','standard') and r['states'] == r['reports'] == '3' and
                        r['status'] in ('OPTIMAL','optimal_exact') and r['sampled_peak_rss_bytes']]
            values = [int(r['sampled_peak_rss_bytes']) for r in selected]
            if values:
                groups.append(dict(algorithm=algorithm, tests=m, samples=len(values),
                                   maximum_bytes=max(values), median_bytes=statistics.median(values)))
    return dict(schema='phase4-memory-evidence-v1', source=str(source.relative_to(root)),
                source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), groups=groups,
                scope='Existing main measured original/standard three-state, three-report completed cases only. '
                      'Sampled process-lifetime RSS, not a guaranteed upper bound for future jobs.')


def calibration(root, source_paths=None):
    """Snapshot immutable attempt records, separated by solver and model shape.

    A censored RSS is a lower bound on a future peak, never a completed measurement.
    source_paths allows exact reproduction of a frozen snapshot after new jobs arrive.
    """
    sources=[root/'experiments/results/phase4/runs.csv'] if source_paths is None else [root/p for p in source_paths]
    if source_paths is None:
        sources += sorted((root/'experiments/results/phase4_extended/attempts').glob('*/*/record.json'))
    grouped=defaultdict(list)
    hashes={}
    for source in sources:
        if source.suffix=='.csv':
            with source.open() as f:
                rows=list(csv.DictReader(f))
            rows=[r for r in rows if r['mode']=='main' and r['role']=='measured' and
                  r['profile'] in ('original','standard') and r['states']==r['reports']=='3' and
                  r['status'] in ('OPTIMAL','optimal_exact') and r['algorithm'] in ('original','corrected','irbb')]
            for row in rows:
                row['solver_configuration']='none' if row['algorithm']=='irbb' else 'CPLEX-Phase4'
                row['peak_observed_rss_bytes']=row.get('sampled_peak_rss_bytes')
                row['elapsed']=row.get('elapsed')
        else:
            rows=[json.loads(source.read_text())]
        used=False
        for row in rows:
            if row.get('synthetic_test_record') or row.get('profile') not in ('original','standard'):
                continue
            try:
                peak=int(row.get('peak_observed_rss_bytes') or 0)
                states,reports=int(row['states']),int(row['reports'])
                m=int(row['tests'])
            except (ValueError,KeyError,TypeError):
                continue
            if peak<=0 or states!=3 or reports!=3 or row['algorithm'] not in ('original','corrected','irbb'):
                continue
            complete=bool(row.get('elapsed')) and (row.get('optimality_status') in ('OPTIMAL','optimal_exact') or
                       row.get('status') in ('OPTIMAL','optimal_exact'))
            # Six saved M=6 PaperStyle timeouts cover the full 3,600-second budget.
            full_budget=(row.get('status')=='TIME_LIMIT' and
                         float(row.get('elapsed_censored_seconds') or 0)>=3600)
            grouped[(row['algorithm'],m,row['solver_configuration'],states,reports)].append(
                dict(peak=peak,complete=complete,full_budget=full_budget))
            used=True
        if used:
            hashes[str(source.relative_to(root))]=hashlib.sha256(source.read_bytes()).hexdigest()
    groups=[]
    for (method,m,solver,states,reports),values in sorted(grouped.items()):
        peaks=[v['peak'] for v in values]
        groups.append(dict(algorithm=method,tests=m,solver_configuration=solver,states=states,reports=reports,
                           samples=len(values),complete_samples=sum(v['complete'] for v in values),
                           censored_samples=sum(not v['complete'] for v in values),
                           full_budget_censored_samples=sum(v['full_budget'] for v in values),
                           time_seconds=3600,maximum_bytes=max(peaks),median_bytes=statistics.median(peaks)))
    return dict(schema='phase4-memory-evidence-v2',sources=hashes,groups=groups,
                scope='Saved original/standard three-state, three-report process-lifetime peaks. '
                      'Extended configurations are separate; historical CPLEX-Phase4 is fallback evidence only. '
                      'Interrupted/time-limited observations are censored, not guaranteed future upper bounds.')


if __name__ == '__main__':
    path=ROOT/'experiments/phase4_extended/memory_calibration_v2.json'
    path.write_text(json.dumps(calibration(ROOT),indent=2,sort_keys=True)+'\n')
    print(f'Wrote existing-measurement snapshot: {path}; no optimization')
