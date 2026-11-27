"""Read saved diagnostics only; never reload a solver or reconstruct its model."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]


def diagnosis(root):
    folder=root/'experiments/results/phase4_extended/jobs'
    files={p.stem:p for p in folder.glob('*.json')}
    rows={key:json.loads(path.read_text()) for key,path in files.items()}
    findings=[]
    sources={}
    for key,row in sorted(rows.items()):
        if not (row['algorithm']=='corrected' and row['tests']==5 and
                row['solver_configuration']=='CPLEX-PaperStyle' and row['status']=='ERROR'):
            continue
        result={k:row.get(k) for k in ('job_id','termination_reason','optimality_status','raw_status','returncode',
                 'elapsed','peak_observed_rss_bytes','raw_invalid_test_rows','raw_invalid_drilling_rows',
                 'missing_reachable_rows','invalid_reachable_rows','nominal_objective','policy_complete')}
        for method,solver,label in [('irbb','none','irbb_value'),('corrected','CPLEX-Default','default_policy_value')]:
            reference=row['instance_id']+'__'+method+'__'+solver
            if reference in rows:
                result[label]=rows[reference].get('best_feasible_objective')
                sources[str(files[reference].relative_to(root))]=hashlib.sha256(files[reference].read_bytes()).hexdigest()
        if result.get('irbb_value') is not None and result.get('nominal_objective') is not None:
            result['nominal_minus_irbb']=result['nominal_objective']-result['irbb_value']
        result['confirmed_stage']=('post_solve_policy_recovery_validation'
            if row.get('termination_reason')=='INVALID_RECOVERED_POLICY' and row.get('optimality_status')=='OPTIMAL'
            else 'other_or_unavailable')
        findings.append(result)
        sources[str(files[key].relative_to(root))]=hashlib.sha256(files[key].read_bytes()).hexdigest()
    return dict(schema='phase4-saved-error-diagnosis-v1',sources=sources,findings=findings,
        decoder_integrality_tolerance=1e-6,cplex_documented_default_integrality_tolerance=1e-5,
        retained_test_action_big_m_at_m5=131072,
        conclusion='Saved solver-optimal results fail strict policy recovery, with materially inflated nominal values. '
                   'No recorded RSS/time limit event caused these errors. Large compatibility multipliers and '
                   'solver/decoder tolerance mismatch are a plausible numerical mechanism; '
                   'raw z values are not saved, so individual deviations cannot be proved retrospectively. '
                   'Do not loosen validation, relabel old errors or change the scientific configuration silently.',
        reference='https://www.ibm.com/docs/en/icos/22.1.1?topic=parameters-integrality-tolerance')


if __name__=='__main__':
    path=ROOT/'experiments/phase4_extended/saved_error_diagnosis.json'
    path.write_text(json.dumps(diagnosis(ROOT),indent=2,sort_keys=True)+'\n')
    print(f'Wrote read-only saved-result diagnosis to {path}; no optimization')
