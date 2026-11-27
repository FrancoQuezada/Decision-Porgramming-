"""Synthetic 150/250 campaigns; no optimization imports or algorithm calls."""
import contextlib
import ast
import copy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/'problems/oil_wildcatter/scripts/phase4_extended'))
import benchmark as b
import protocol as p
from calibrate_memory import calibration


FROZEN_INPUTS = ROOT / 'experiments/phase4/original_raw'


class Migration(unittest.TestCase):
    def setUp(self):
        if not FROZEN_INPUTS.is_dir():
            self.skipTest("requires frozen Phase 4 inputs")
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.output=Path(self.tmp.name)
        self.c=b.load_config(b.CONFIG)
        self.c['execution'].update(poll_seconds=.01,idle_timeout_seconds=.1)
        self.manifest=json.loads((ROOT/self.c['execution']['manifest']).read_text())
        self.jobs=b.make_jobs(self.manifest,self.c)
        # This positive migration fixture represents unchanged scientific sources across
        # scheduler revisions. A real earlier campaign retains its own source hashes.
        self.legacy = dict(schema='phase4-extended-protocol-v1', julia_executable='julia',
                           configuration=self.c, manifest=self.manifest)
        hashes = self.current()['scientific']['source_hashes'].copy()
        del hashes[p.CONTRACT]
        hashes[p.SCHEDULER] = p.LEGACY_SCHEDULER_SHA256
        self.legacy['source_hashes'] = hashes
        self.legacy_bytes = json.dumps(self.legacy, sort_keys=True).encode()

    def current(self,c=None):
        with patch.dict(os.environ,{'DP_BENCHMARK_JULIA':self.legacy['julia_executable']}):
            return b.fingerprint(c or self.c,self.manifest)

    def fixture(self,n=150):
        (self.output/'protocol.json').write_bytes(self.legacy_bytes)
        (self.output/'environment.json').write_text('{"synthetic_test_environment":true}\n')
        solver=b.read_toml(ROOT/self.c['execution']['solver_config'])
        for job in self.jobs[:n]:
            row=dict(job,synthetic_test_record=True,status='OPTIMAL',attempted=True,attempt=1,
                     julia_version='1.11.7',julia_threads=1,blas_threads=1,
                     thread_environment={k:'1' for k in ('JULIA_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')},
                     elapsed=.01,certified_optimal=job['algorithm']!='original',best_feasible_objective=3.,
                     best_upper_bound=3.,policy_value_exact='3//1')
            if job['algorithm']!='irbb':
                row.update(cplex_parameters=dict(solver['common'],**solver[job['solver_configuration']],
                                                 CPXPARAM_TimeLimit=self.c['limits']['time_seconds']),
                           solver_version='22.1.1',optimization_threads=1)
            b.atomic_json(b.terminal_path(self.output,job),row)

    def migrate(self,apply=False,current=None):
        return p.migrate(self.output,current or self.current(),self.jobs,self.c,ROOT,b.atomic_json,
                         b.read_toml,b.live_marker,apply=apply)

    def resume_mock(self,c=None,jobs=None,events=None,memory=None):
        def command(job,folder):
            return [sys.executable,str(Path(__file__).with_name('mock_worker.py')),str(folder),'ok','.005']
        with contextlib.redirect_stdout(io.StringIO()):
            return b.execute_campaign(jobs or self.jobs,c or self.c,self.output,self.current(c),
                       command_factory=command,memory_reader=memory or (lambda:128*b.GIB),
                       event_callback=events.append if events is not None else None)

    def test_audit_and_migration_preserve_150_result_bytes_and_metadata(self):
        self.fixture()
        before=p.inventory(self.output)
        preview=self.migrate()
        self.assertFalse(preview['applied'])
        self.assertEqual((preview['saved_records'],preview['pending']),(150,250))
        self.assertEqual(p.inventory(self.output),before)
        applied=self.migrate(apply=True)
        self.assertEqual(applied['statuses'],{'OPTIMAL':150})
        p.verify_preserved(self.output,before,exclude_protocol=True)
        archived=self.output/'protocol_history'/applied['legacy_protocol_sha256']/'protocol.json'
        self.assertEqual(archived.read_bytes(),self.legacy_bytes)
        self.assertEqual(len(b.read_results(self.output)),150)
        self.assertTrue(self.migrate(apply=True)['already_migrated'])

    def test_resume_after_migration_never_reexecutes_any_completed_job(self):
        self.fixture()
        before={j['job_id']:b.digest(b.terminal_path(self.output,j)) for j in self.jobs[:150]}
        self.migrate(apply=True)
        events=[]
        self.assertEqual(self.resume_mock(events=events),0)
        launched={e['job_id'] for e in events if e['event']=='launched'}
        self.assertFalse(launched & before.keys())
        excluded={j['job_id'] for j in self.jobs[150:] if b.permanent_exclusion(j,self.c)}
        self.assertEqual(launched,{j['job_id'] for j in self.jobs[150:]}-excluded)
        self.assertEqual(len(b.read_results(self.output)),400)
        for job in self.jobs[:150]:
            self.assertEqual(b.digest(b.terminal_path(self.output,job)),before[job['job_id']])
        self.assertLessEqual(max(e['concurrency'] for e in events if e['event']=='launched'),12)
        events.clear()
        self.assertEqual(self.resume_mock(events=events),0)
        self.assertFalse(any(e['event']=='launched' for e in events))

    def test_operational_changes_create_epochs_without_invalidating_results(self):
        self.fixture()
        self.migrate(apply=True)
        before={j['job_id']:b.digest(b.terminal_path(self.output,j)) for j in self.jobs[:150]}
        changed=copy.deepcopy(self.c)
        changed['hardware']['max_concurrent_jobs']=7
        changed['memory_reservations']['irbb_gib_by_tests']=[1.5]*8
        changed['execution']['idle_timeout_seconds']=.2
        self.assertEqual(self.current()['scientific'],self.current(changed)['scientific'])
        self.assertNotEqual(self.current()['operational_sha256'],self.current(changed)['operational_sha256'])
        self.assertEqual(self.resume_mock(c=changed,jobs=self.jobs[:150]),0)
        for job in self.jobs[:150]:
            self.assertEqual(b.digest(b.terminal_path(self.output,job)),before[job['job_id']])
        self.assertGreaterEqual(len(list((self.output/'operations').glob('*.json'))),2)

    def test_legacy_requires_explicit_migration_before_any_launch(self):
        self.fixture(1)
        with self.assertRaisesRegex(RuntimeError,'explicit migration'):
            self.resume_mock(jobs=self.jobs[:2])
        self.assertEqual((self.output/'protocol.json').read_bytes(),self.legacy_bytes)

    def test_scientific_changes_time_tolerance_solver_or_source_fail_closed(self):
        self.fixture(1)
        for field in ('time_seconds','absolute'):
            changed=copy.deepcopy(self.c)
            if field=='time_seconds':
                changed['limits'][field]=3599
            else:
                changed['tolerances'][field]=1e-5
            with self.assertRaisesRegex(RuntimeError,'Scientific incompatibility'):
                self.migrate(apply=True,current=self.current(changed))
        current=self.current()
        current['scientific']['configuration']['warmup']=False
        current['scientific_sha256']=p.object_hash(current['scientific'])
        with self.assertRaisesRegex(RuntimeError,'Scientific incompatibility'):
            self.migrate(current=current)
        self.assertEqual((self.output/'protocol.json').read_bytes(),self.legacy_bytes)

    def test_invalid_saved_solver_settings_refuse_migration_without_writes(self):
        self.fixture(1)
        path=b.terminal_path(self.output,self.jobs[0])
        row=json.loads(path.read_text())
        row['cplex_parameters']['CPXPARAM_Threads']=2
        b.atomic_json(path,row)
        before=p.inventory(self.output)
        with self.assertRaisesRegex(RuntimeError,'CPLEX parameters'):
            self.migrate(apply=True)
        self.assertEqual(p.inventory(self.output),before)

    def test_saved_input_mismatch_refuses_migration(self):
        self.fixture(1)
        path=b.terminal_path(self.output,self.jobs[0])
        row=json.loads(path.read_text())
        row['seed']+=1
        b.atomic_json(path,row)
        with self.assertRaisesRegex(RuntimeError,'identity/input mismatch'):
            self.migrate(apply=True)

    def test_completed_result_tampering_after_migration_is_detected(self):
        self.fixture(1)
        self.migrate(apply=True)
        path=b.terminal_path(self.output,self.jobs[0])
        row=json.loads(path.read_text())
        row['elapsed']=99.
        b.atomic_json(path,row)
        with self.assertRaisesRegex(RuntimeError,'Artifact changed'):
            self.resume_mock(jobs=self.jobs[:2])

    def test_unclassified_new_settings_are_not_silently_operational(self):
        changed=copy.deepcopy(self.c)
        changed['execution']['new_algorithm_option']='unsafe'
        with self.assertRaisesRegex(ValueError,'Unclassified'):
            self.current(changed)

    def test_no_active_jobs_explains_all_constraints_exits_and_can_resume(self):
        self.fixture(1)
        self.migrate(apply=True)
        events=[]
        self.assertEqual(self.resume_mock(jobs=self.jobs[:3],events=events,memory=lambda:2*b.GIB),75)
        queued=[e for e in events if e['event']=='queued']
        self.assertTrue(queued)
        detail=queued[0]['blocked_jobs'][0]
        self.assertIn('AVAILABLE_MEMORY_HEADROOM',detail['reasons'])
        self.assertGreater(detail['deficit_bytes'],0)
        self.assertIn('MemAvailable=',b.explain_block(detail))
        self.assertIn('required=',b.explain_block(detail))
        self.assertEqual(len(b.read_results(self.output)),1)
        state=json.loads((self.output/'scheduler_state.json').read_text())
        self.assertEqual(state['state'],'RESOURCE_BLOCKED')
        self.assertEqual(state['queued'],2)
        self.assertEqual(self.resume_mock(jobs=self.jobs[:3]),0)
        self.assertEqual(len(b.read_results(self.output)),3)

    def test_large_rdp_memory_limits_concurrency_below_twelve(self):
        large=next(j for j in self.jobs if j['algorithm']=='corrected' and j['tests']==7)
        irbb=next(j for j in self.jobs if j['algorithm']=='irbb' and j['tests']==8)
        self.assertLessEqual(irbb['reservation_bytes'],2*b.GIB)
        self.assertEqual(large['reservation_bytes'],12*b.GIB)
        active=[dict(job=large,rss=b.GIB)]
        self.assertTrue(b.admission(large,active,self.c,128*b.GIB))
        active=[dict(job=large,rss=12*b.GIB)]*2
        detail=b.admission_details(large,active,self.c,128*b.GIB)
        self.assertIn('GLOBAL_COMMITTED_MEMORY',detail['reasons'])
        self.assertFalse(detail['admitted'])
        active=[dict(job=irbb,rss=12*b.GIB)]*2
        self.assertFalse(b.admission(irbb,active,self.c,128*b.GIB))

    def test_calibration_is_reproducible_from_existing_measurements(self):
        expected=json.loads((ROOT/self.c['execution']['memory_calibration']).read_text())
        self.assertEqual(calibration(ROOT,source_paths=expected['sources']),expected)
        group=next(g for g in expected['groups'] if g['algorithm']=='irbb' and g['tests']==8)
        self.assertGreater(group['samples'],0)
        self.assertLess(group['maximum_bytes'],2*b.GIB)

    def test_scientific_worker_command_is_identical_to_audited_legacy_command(self):
        old=ast.parse((ROOT/'local_archive/legacy_code/scripts/phase4_extended/legacy_scheduler_v1.py.txt').read_text())
        assignment=next(n for n in ast.walk(old) if isinstance(n,ast.Assign) and
                        any(isinstance(t,ast.Name) and t.id=='command' for t in n.targets))
        expression=ast.Expression(assignment.value.orelse)
        # Evaluate only the archived argv list constructor, never a command or solve.
        expected=eval(compile(expression,'<audited argv constructor>','eval'),
            dict(os=os,Path=Path,__file__=b.__file__,ROOT=ROOT,job=self.jobs[0],c=self.c,folder=self.output))
        self.assertEqual(b.command_for_job(self.jobs[0],self.c,self.output,ROOT),expected)
        self.assertEqual(b.digest(ROOT/p.CONTRACT),p.CONTRACT_SHA256)

    def test_memory_monitor_counts_children_spawned_from_any_worker_thread_once(self):
        contents={'/proc/100/status':'VmRSS: 1000 kB\nVmHWM: 1100 kB\n',
                  '/proc/200/status':'VmRSS: 500 kB\nVmHWM: 600 kB\n',
                  '/proc/100/task/100/children':'200',
                  '/proc/100/task/101/children':'200',
                  '/proc/200/task/200/children':''}
        for pid in (100,200):
            contents[f'/proc/{pid}/stat']=f'{pid} (mock) '+' '.join(['R']+['0']*18+['1'])
        children={'/proc/100/task':[Path('/proc/100/task/100/children'),Path('/proc/100/task/101/children')],
                  '/proc/200/task':[Path('/proc/200/task/200/children')]}
        with patch.object(Path,'read_text',lambda path,*args,**kw:contents[str(path)]),\
             patch.object(Path,'glob',lambda path,pattern:iter(children[str(path)])):
            self.assertEqual(b.process_memory(100),(1500*1024,1700*1024))


if __name__=='__main__':
    unittest.main(verbosity=2)
