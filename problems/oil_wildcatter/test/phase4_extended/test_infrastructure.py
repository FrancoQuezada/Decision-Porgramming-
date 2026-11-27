"""Run directly with unittest; never include root runtests.jl (which solves)."""
import contextlib
import copy
import fcntl
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'problems/oil_wildcatter/scripts/phase4_extended'))
import benchmark as b
import report
from prepare import select_inputs


class Infrastructure(unittest.TestCase):
    def setUp(self):
        self.c = b.load_config(b.CONFIG)
        self.c['execution']['poll_seconds'] = .01
        self.c['limits'].update(time_seconds=2, initialization_seconds=2,
                                validation_seconds=2, termination_grace_seconds=.1)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name)

    def jobs(self, sizes):
        return [dict(job_id=f'MOCK_{k}', instance_id=f'MOCK_INSTANCE_{k}', dataset='informative',
                     seed=k, tests=m, states=3, reports=3, algorithm='irbb', solver_configuration='none',
                     tier=b.tier_of(m), reservation_bytes=2*b.GIB) for k, m in enumerate(sizes)]

    def command(self, mode='ok', duration=.04):
        return lambda job, folder: [sys.executable, str(Path(__file__).with_name('mock_worker.py')),
                                    str(folder), mode, str(duration)]

    def run_mock(self, jobs, mode='ok', duration=.04, **kw):
        scientific=dict(synthetic_test_protocol=True)
        operations=dict(configuration=copy.deepcopy(self.c))
        protocol=dict(schema=b.campaign_protocol.SCHEMA,scientific=scientific,operational=operations,
                      scientific_sha256=b.campaign_protocol.object_hash(scientific),
                      operational_sha256=b.campaign_protocol.object_hash(operations))
        with contextlib.redirect_stdout(io.StringIO()):
            return b.execute_campaign(jobs, self.c, self.output, protocol,
                    command_factory=self.command(mode, duration), memory_reader=lambda: 128*b.GIB, **kw)

    @unittest.skipUnless((ROOT/'experiments/phase4/inputs.tar.gz').is_file(), 'requires frozen Phase 4 inputs')
    def test_plan_frozen_inputs_no_generation_or_solving(self):
        m = select_inputs(ROOT, self.c)
        jobs = b.make_jobs(m, self.c)
        self.assertEqual(len(m['instances']), 80)
        self.assertEqual(len(jobs), 400)
        self.assertEqual(len({j['job_id'] for j in jobs}), 400)
        self.assertEqual(sum(j['algorithm']=='irbb' for j in jobs), 80)
        for dataset in ('original', 'informative'):
            for size in range(1,9):
                cases = [i for i in m['instances'] if i['dataset']==dataset and i['tests']==size]
                self.assertEqual(len(cases), 5)
                self.assertTrue(all(i['states']==i['reports']==3 for i in cases))
        self.assertEqual({i['profile'] for i in m['instances'] if i['dataset']=='informative'}, {'standard'})
        corrected = next(j for j in jobs if j['tests']==6 and j['algorithm']=='corrected')
        self.assertGreater(corrected['estimated_variables'],100000)
        self.assertFalse(b.permanent_exclusion(corrected,self.c))
        large = next(j for j in jobs if j['tests']==8 and j['algorithm']=='corrected')
        self.assertTrue(b.permanent_exclusion(large,self.c))

    def test_configurable_concurrency_twelve_for_all_sizes(self):
        for tier, cap in [('small',12), ('medium',12), ('large',12)]:
            job = self.jobs([1 if tier=='small' else 4 if tier=='medium' else 5])[0]
            for count in range(cap+1):
                active = [dict(job=job, rss=0) for _ in range(count)]
                self.assertEqual(b.admission(job,active,self.c,128*b.GIB), count<cap)
        small, large = self.jobs([1,8])
        self.assertTrue(b.admission(large,[dict(job=small,rss=0)],self.c,128*b.GIB))

    def test_memory_admission_reservations_rss_and_os_headroom(self):
        job = self.jobs([1])[0]
        self.assertFalse(b.admission(job,[],self.c,4*b.GIB))
        self.assertTrue(b.admission(job,[],self.c,5*b.GIB))
        active = [dict(job=job,rss=23*b.GIB)]
        self.assertFalse(b.admission(job,active,self.c,128*b.GIB))
        active = [dict(job=dict(job,reservation_bytes=16*b.GIB),rss=b.GIB)]
        self.assertTrue(b.admission(job,active,self.c,20*b.GIB))

    def test_live_process_concurrency_and_resume_no_duplicates(self):
        jobs = self.jobs([1]*18)
        events = []
        self.assertEqual(self.run_mock(jobs,duration=.08,event_callback=events.append),0)
        launches = [e for e in events if e['event']=='launched']
        self.assertEqual(len(launches),18)
        self.assertEqual(max(e['concurrency'] for e in launches),12)
        records = b.read_results(self.output)
        self.assertEqual(len(records),18)
        self.assertTrue(all(r['synthetic_test_record'] for r in records.values()))
        self.assertTrue(all(1<=r['solve_concurrency_mean']<=12 for r in records.values()))
        stamps = {p:p.stat().st_mtime_ns for p in (self.output/'jobs').glob('*')}
        self.run_mock(jobs,event_callback=events.append)
        self.assertEqual(len([e for e in events if e['event']=='launched']),18)
        self.assertTrue(all(p.stat().st_mtime_ns==t for p,t in stamps.items()))
        self.assertFalse(list(self.output.rglob('*.tmp')))
        self.assertEqual(b.job_states(jobs,self.output)['completed'],18)

    def test_medium_and_large_mock_process_caps(self):
        for sizes,cap in [([4]*14,12),([5,6,7,8]*4,12)]:
            out = self.output/f'{sizes[0]}_{cap}'
            events=[]
            science={'synthetic_test_protocol':True}
            operations={'mock':True}
            protocol=dict(schema=b.campaign_protocol.SCHEMA,scientific=science,operational=operations,
                          scientific_sha256=b.campaign_protocol.object_hash(science),
                          operational_sha256=b.campaign_protocol.object_hash(operations))
            with contextlib.redirect_stdout(io.StringIO()):
                b.execute_campaign(self.jobs(sizes),self.c,out,protocol,command_factory=self.command(duration=.04),
                                   memory_reader=lambda:128*b.GIB,event_callback=events.append)
            self.assertEqual(max(e['concurrency'] for e in events if e['event']=='launched'),cap)

    def test_timeout_missing_gap_and_separate_initialization(self):
        self.c['limits']['time_seconds']=.08
        jobs=self.jobs([1])
        self.run_mock(jobs,duration=.8)
        row=b.read_results(self.output)['MOCK_0']
        self.assertEqual(row['status'],'TIME_LIMIT')
        self.assertNotIn('relative_gap',row)
        self.assertNotIn('best_upper_bound',row)
        self.assertIn('elapsed_censored_seconds',row)
        self.assertFalse(list(self.output.rglob('running.json')))

    def test_initialization_timeout_and_worker_failure(self):
        self.c['limits']['initialization_seconds']=.08
        self.run_mock(self.jobs([1]),mode='initialization',duration=.8)
        self.assertEqual(b.read_results(self.output)['MOCK_0']['status'],'INITIALIZATION_TIMEOUT')
        self.run_mock(self.jobs([1]),mode='exit',retry_failed=True)
        self.assertEqual(b.read_results(self.output)['MOCK_0']['status'],'WORKER_EXIT')
        self.assertEqual(len(list((self.output/'attempts/MOCK_0').glob('[0-9]*'))),2)

    def test_validation_timeout_preserves_solve_checkpoint(self):
        self.c['limits']['validation_seconds']=.08
        self.run_mock(self.jobs([1]),mode='validation')
        row=b.read_results(self.output)['MOCK_0']
        self.assertEqual(row['status'],'VALIDATION_TIMEOUT')
        self.assertTrue(row['checkpoint_available'])
        self.assertFalse(row['certified_optimal'])
        self.assertEqual(row['best_upper_bound'],3.)

    def test_memory_termination_and_resource_exclusion_are_distinct(self):
        self.c['limits']['per_job_memory_gib']=.004
        jobs=self.jobs([1])
        jobs[0]['reservation_bytes']=1024
        self.run_mock(jobs,duration=.8)
        self.assertEqual(b.read_results(self.output)['MOCK_0']['status'],'MEMORY_LIMIT')
        jobs=self.jobs([1,1])
        jobs[1]['reservation_bytes']=100*b.GIB
        self.run_mock(jobs)
        row=b.read_results(self.output)['MOCK_1']
        self.assertEqual(row['status'],'SKIPPED_RESOURCE')
        self.assertFalse(row['attempted'])

    def test_interrupt_cleanup_and_resume(self):
        jobs=self.jobs([1,1])
        def interrupt(e):
            if e['event']=='launched':
                raise KeyboardInterrupt
        self.assertEqual(self.run_mock(jobs,duration=.8,event_callback=interrupt),130)
        self.assertEqual(b.job_states(jobs,self.output)['interrupted'],1)
        self.assertEqual(b.job_states(jobs,self.output)['pending'],1)
        self.run_mock(jobs)
        self.assertEqual(b.job_states(jobs,self.output)['completed'],2)
        self.assertEqual(len(list((self.output/'attempts/MOCK_0').glob('[0-9]*'))),2)

    def test_protocol_drift_and_scheduler_lock(self):
        self.run_mock([])
        with self.assertRaises(RuntimeError):
            b.execute_campaign([],self.c,self.output,{'different':True})
        with (self.output/'.scheduler.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(RuntimeError):
                self.run_mock([])

    def test_recover_worker_completion_after_scheduler_crash_without_reexecution(self):
        jobs=self.jobs([1])
        self.run_mock([])  # An interrupted campaign already has its scientific protocol.
        folder=self.output/'attempts/MOCK_0/0001'
        folder.mkdir(parents=True)
        (folder/'result.toml').write_text('status="OPTIMAL"\ncertified_optimal=true\n'
            'synthetic_test_record=true\nbest_feasible_objective=3.0\nbest_upper_bound=3.0\n')
        events=[]
        self.run_mock(jobs,event_callback=events.append)
        self.assertFalse(any(e['event']=='launched' for e in events))
        row=b.read_results(self.output)['MOCK_0']
        self.assertTrue(row['recovered_after_scheduler_exit'])
        self.assertTrue(row['parent_metrics_unavailable'])
        self.assertEqual(row['relative_gap'],0.)

    def test_live_orphan_prevents_duplicate_job(self):
        job=self.jobs([1])[0]
        folder=self.output/'attempts/MOCK_0/0001'
        folder.mkdir(parents=True)
        ticks=Path(f'/proc/{os.getpid()}/stat').read_text().split(') ',1)[1].split()[19]
        b.atomic_json(folder/'running.json',dict(pid=os.getpid(),proc_start_ticks=ticks))
        with self.assertRaises(RuntimeError):
            self.run_mock([job])
        self.assertFalse(b.read_results(self.output))

    def test_global_actual_rss_limit(self):
        self.c['hardware']['global_experiment_ram_gib']=.025
        jobs=self.jobs([1]*4)
        for j in jobs:
            j['reservation_bytes']=1024
        self.run_mock(jobs,duration=.5)
        rows=b.read_results(self.output).values()
        self.assertTrue(any(r['status']=='GLOBAL_MEMORY_LIMIT' for r in rows))

    def test_gap_consistency_and_unknown_bound(self):
        row=dict(status='TIME_LIMIT',best_feasible_objective=2.)
        b.finalize_gap(row,self.c)
        self.assertNotIn('relative_gap',row)
        row['best_upper_bound']=3.
        b.finalize_gap(row,self.c)
        self.assertEqual(row['relative_gap'],.5)
        row['best_upper_bound']=1.
        b.finalize_gap(row,self.c)
        self.assertEqual(row['status'],'ERROR')
        self.assertNotIn('relative_gap',row)
        row=dict(status='OPTIMAL',certified_optimal=True,elapsed=3.)
        b.completed_limits(row,self.c)
        self.assertEqual(row['status'],'TIME_LIMIT')
        self.assertFalse(row['certified_optimal'])
        row=dict(status='OPTIMAL',certified_optimal=True,self_high_water_bytes=17*b.GIB)
        b.completed_limits(row,self.c)
        self.assertEqual(row['status'],'MEMORY_LIMIT')

    def test_exact_concurrency_interval_accounting_for_subpoll_solves(self):
        s=b.concurrency_stats([[0,10],[2,4],[3,6]],2.1,2.2)
        self.assertEqual(s,dict(min=2,max=2,mean=2.))
        s=b.concurrency_stats([[0,10],[2,4],[3,6]],2,6)
        self.assertAlmostEqual(s['mean'],2.25)
        self.assertEqual((s['min'],s['max']),(2,3))

    def test_paired_statistics_missing_data_and_nominal_scope(self):
        jobs=self.jobs([1,1,1])
        a=[dict(j,algorithm='corrected',elapsed=t,certified_optimal=ok,status='OPTIMAL' if ok else 'TIME_LIMIT')
           for j,t,ok in zip(jobs,[10,100,1000],[True,True,False])]
        i=[dict(j,elapsed=t,certified_optimal=ok,status='OPTIMAL' if ok else 'TIME_LIMIT')
           for j,t,ok in zip(jobs,[2,5,1],[True,False,True])]
        p=report.paired(a,i)
        self.assertEqual(p['jointly_solved'],1)
        self.assertEqual(p['median_paired_speedup'],5.)
        self.assertEqual(p['rdp_mean_paired'],10.)
        self.assertEqual(p['irbb_mean_paired'],2.)
        self.assertEqual((p['rdp_exclusive'],p['irbb_exclusive']),(1,1))
        self.assertIsNone(report.aggregate([dict(jobs[0],status='PENDING')])['median_gap'])
        self.assertIsNone(report.stats([{'elapsed':None}],'elapsed'))
        self.assertTrue(report.is_optimal(dict(algorithm='original',status='OPTIMAL',certified_optimal=False)))

    def test_empty_reports_latex_missing_values_and_figures(self):
        m=json.loads((ROOT / self.c['execution']['manifest']).read_text())
        jobs=b.make_jobs(m,self.c)
        with contextlib.redirect_stdout(io.StringIO()):
            report.summarize(jobs,self.c,self.output)
        f=self.output/'reports'
        self.assertEqual(json.loads((f/'summary.json').read_text())['saved_jobs'],0)
        for table in ('6A','7A','6B','7B'):
            tex=(f/f'table{table}.tex').read_text()
            self.assertIn('N=5',tex)
            self.assertIn('--',tex)
            self.assertNotIn('None',tex)
            self.assertNotIn('nan',tex)
            self.assertIn('\\begin{tabular}',tex)
            self.assertIn(r'\#c',tex)
        for figure in ('runtime','optimality','gaps','memory'):
            self.assertTrue((f/f'{figure}.pdf').stat().st_size>0)
            self.assertTrue((f/f'{figure}.png').stat().st_size>0)

    def test_agreement_fails_closed(self):
        j=self.jobs([1])[0]
        rows=[dict(j,algorithm='corrected',solver_configuration='CPLEX-Default',status='OPTIMAL',
                   certified_optimal=True,best_feasible_objective=4.),
              dict(j,status='OPTIMAL',certified_optimal=True,best_feasible_objective=3.)]
        self.assertFalse(report.agreement(rows,self.c)[0]['within_tolerance'])


if __name__=='__main__':
    unittest.main(verbosity=2)
