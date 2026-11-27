"""Operational memory reservations and explainable admission decisions."""
import math

GIB = 1024**3


def reservation(job,c):
    return reservation_details(job,c)['reservation_bytes']


def reservation_details(job,c):
    method, m = job['algorithm'],job['tests']
    floor = c['memory_reservations'][method+'_gib_by_tests'][m-1]*GIB
    groups=[r for r in c.get('_memory_calibration',{}).get('groups',[]) if r['algorithm']==method and r['tests']==m
            and r.get('states',3)==job.get('states') and r.get('reports',3)==job.get('reports')]
    exact=[r for r in groups if r.get('solver_configuration')==job['solver_configuration'] and
           (r.get('time_seconds',c['limits']['time_seconds'])==c['limits']['time_seconds'])]
    qualified=[r for r in exact if r.get('complete_samples',0)+r.get('full_budget_censored_samples',0)
               >=c['memory_estimates']['minimum_samples']]
    selected=qualified or exact or groups
    calibrated=bool(qualified)
    if calibrated:
        floor=c['memory_reservations']['calibrated_min_gib']*GIB
    factor=c['memory_estimates']['observed_safety_factor']
    if any(r.get('censored_samples',0) for r in selected):
        factor=max(factor,c['memory_estimates']['censored_safety_factor'])
    observed=max((r['maximum_bytes'] for r in selected),default=0)
    padded=observed*factor+c['memory_estimates']['observed_margin_gib']*GIB if observed else 0
    predicted=max(floor,padded,job.get('estimated_memory_bytes',0))
    quantum=c['memory_estimates']['reservation_quantum_gib']*GIB
    return dict(reservation_bytes=math.ceil(predicted/quantum)*math.ceil(quantum),
                reservation_source='solver_calibrated' if calibrated else 'conservative_fallback',
                calibration_samples=sum(r['samples'] for r in selected),
                calibration_censored_samples=sum(r.get('censored_samples',0) for r in selected),
                calibration_maximum_bytes=observed,calibration_safety_factor=factor)


def launch_memory(job,c):
    """Use observed RSS before launch; retain model estimates if RSS is unknown."""
    observed=job.get('calibration_maximum_bytes',0)
    estimate=(observed+c['memory_estimates']['rss_growth_margin_gib']*GIB if observed else
              job.get('estimated_memory_bytes',job['reservation_bytes']))
    return min(job['reservation_bytes'],max(c['memory_reservations']['calibrated_min_gib']*GIB,estimate))


def admission_details(job,active,c,available):
    h=c['hardware']
    resident=sum(a.get('rss',0) for a in active)
    margin=c['memory_estimates']['rss_growth_margin_gib']*GIB
    committed=sum(a['rss']+margin if a.get('rss',0)>0 else launch_memory(a['job'],c) for a in active)
    candidate=launch_memory(job,c)
    # MemAvailable already excludes resident pages. Reserve only additional growth.
    unresident=committed-resident
    required=c['hardware']['reserved_system_ram_gib']*GIB+unresident+candidate
    same_tier=sum(a['job']['tier']==job['tier'] for a in active)
    reasons=[]
    if len(active)>=h['max_concurrent_jobs']:
        reasons.append('GLOBAL_PROCESS_CAP')
    if same_tier>=c['parallelism'][job['tier']+'_max_jobs']:
        reasons.append('TIER_PROCESS_CAP')
    if job['reservation_bytes']>c['limits']['per_job_memory_gib']*GIB:
        reasons.append('JOB_MEMORY_ESTIMATE_EXCEEDS_LIMIT')
    if committed+candidate>h['global_experiment_ram_gib']*GIB:
        reasons.append('GLOBAL_COMMITTED_MEMORY')
    if available<required:
        reasons.append('AVAILABLE_MEMORY_HEADROOM')
    return dict(admitted=not reasons,reasons=reasons,job_id=job['job_id'],algorithm=job['algorithm'],
                tests=job['tests'],active_workers=len(active),global_process_cap=h['max_concurrent_jobs'],
                tier_active_workers=same_tier,tier_process_cap=c['parallelism'][job['tier']+'_max_jobs'],
                reservation_bytes=job['reservation_bytes'],committed_bytes=committed,
                launch_bytes=candidate,
                active_resident_bytes=resident,
                global_budget_bytes=h['global_experiment_ram_gib']*GIB,
                available_bytes=available,system_floor_bytes=h['reserved_system_ram_gib']*GIB,
                active_unresident_reservations_bytes=unresident,required_available_bytes=required,
                deficit_bytes=max(0,required-available))


def explain_block(detail):
    return (f"{detail['job_id']}: {','.join(detail['reasons']) or 'ADMITTED'}; "
            f"workers={detail['active_workers']}/{detail['global_process_cap']}; "
            f"launch={detail['launch_bytes']/GIB:.3f} GiB; estimate={detail['reservation_bytes']/GIB:.3f} GiB; "
            f"committed={detail['committed_bytes']/GIB:.3f}/{detail['global_budget_bytes']/GIB:.3f} GiB; "
            f"MemAvailable={detail['available_bytes']/GIB:.3f} GiB; "
            f"required={detail['required_available_bytes']/GIB:.3f} GiB "
            f"(system={detail['system_floor_bytes']/GIB:.3f}, "
            f"growth={detail['active_unresident_reservations_bytes']/GIB:.3f}, "
            f"launch={detail['launch_bytes']/GIB:.3f}); deficit={detail['deficit_bytes']/GIB:.3f} GiB")
