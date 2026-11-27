"""Operational resource tests only; synthetic workers never call an optimizer."""
import contextlib
import copy
import io
import json
import math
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
from resource_monitor import ProcessTreeSampler
from scheduling import reservation_details
from diagnose_saved_errors import diagnosis
import test_migration as migration_fixture


class ResourceReview(unittest.TestCase):
    def setUp(self):
        self.c=b.load_config(b.CONFIG)
        self.manifest=json.loads((ROOT/self.c['execution']['manifest']).read_text())
        self.jobs=b.make_jobs(self.manifest,self.c)
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.output=Path(self.tmp.name)

    def job(self,solver):
        return next(j for j in self.jobs if j['algorithm']=='corrected' and j['tests']==6 and j['solver_configuration']==solver)

    def test_calibration_separates_solver_configurations_and_censored_peaks(self):
        default=self.job('CPLEX-Default')
        paper=self.job('CPLEX-PaperStyle')
        self.assertEqual(default['reservation_bytes'],2.25*b.GIB)
        self.assertEqual(paper['reservation_bytes'],4*b.GIB)
        self.assertEqual(paper['reservation_source'],'solver_calibrated')
        self.assertGreater(paper['calibration_censored_samples'],0)
        self.assertGreater(paper['calibration_safety_factor'],default['calibration_safety_factor'])
        self.assertGreater(paper['reservation_bytes'],paper['calibration_maximum_bytes'])

    def test_three_paper_workers_at_observed_rss_admit_more_work(self):
        paper=self.job('CPLEX-PaperStyle')
        active=[dict(job=paper,rss=int(1.9*b.GIB)) for _ in range(3)]
        detail=b.admission_details(paper,active,self.c,19*b.GIB)
        self.assertTrue(detail['admitted'])
        self.assertAlmostEqual(detail['active_unresident_reservations_bytes']/b.GIB,.375,places=6)
        self.assertAlmostEqual(detail['required_available_bytes']/b.GIB,
            3+.375+paper['calibration_maximum_bytes']/b.GIB+.125,places=6)
        # Resident pages are already excluded from MemAvailable, never subtracted again.
        self.assertAlmostEqual(detail['active_resident_bytes']/b.GIB,5.7,places=6)
        self.assertAlmostEqual(detail['committed_bytes']/b.GIB,6.075,places=6)

    def test_simultaneous_growth_still_blocks_unsafe_admission(self):
        paper=self.job('CPLEX-PaperStyle')
        active=[dict(job=paper,rss=int(1.9*b.GIB)) for _ in range(3)]
        detail=b.admission_details(paper,active,self.c,5*b.GIB)
        self.assertFalse(detail['admitted'])
        self.assertIn('AVAILABLE_MEMORY_HEADROOM',detail['reasons'])
        active=[dict(job=paper,rss=4*b.GIB) for _ in range(6)]
        self.assertIn('GLOBAL_COMMITTED_MEMORY',b.admission_details(paper,active,self.c,100*b.GIB)['reasons'])

    def test_insufficient_evidence_keeps_unmeasured_model_floor(self):
        job=dict(self.job('CPLEX-PaperStyle'))
        changed=copy.deepcopy(self.c)
        changed['_memory_calibration']['groups']=[]
        result=reservation_details(job,changed)
        self.assertEqual(result['reservation_bytes'],6*b.GIB)
        self.assertEqual(result['reservation_source'],'conservative_fallback')

    def test_full_budget_censored_samples_qualify_but_short_interruptions_do_not(self):
        changed=copy.deepcopy(self.c)
        group=next(g for g in changed['_memory_calibration']['groups'] if g['algorithm']=='corrected' and
                   g['tests']==6 and g['solver_configuration']=='CPLEX-PaperStyle')
        group['complete_samples']=0
        group['full_budget_censored_samples']=0
        self.assertEqual(reservation_details(self.job('CPLEX-PaperStyle'),changed)['reservation_source'],'conservative_fallback')

    def test_sampler_caches_tree_but_refreshes_rss_and_rejects_reused_child_pid(self):
        identities={100:'1',200:'2'}
        rss={100:100,200:50}
        childfiles={'/proc/100/task':[Path('/proc/100/task/100/children')],
                    '/proc/200/task':[Path('/proc/200/task/200/children')]}
        def read(path,*args,**kw):
            text=str(path)
            if text.endswith('/children'):
                return '200' if '/100/' in text else ''
            pid=int(path.parts[2])
            return f'VmRSS: {rss[pid]} kB\nVmHWM: {rss[pid]} kB\n'
        with patch('resource_monitor.identity',lambda pid:identities.get(pid)),\
             patch.object(Path,'glob',lambda path,pattern:iter(childfiles[str(path)])),\
             patch.object(Path,'read_text',read):
            sampler=ProcessTreeSampler(100,.5)
            self.assertEqual(sampler.sample(0),(150*1024,150*1024))
            rss[100]=200
            self.assertEqual(sampler.sample(.25),(250*1024,250*1024))
            self.assertEqual(sampler.tree_scans,1)
            identities[200]='reused'
            self.assertEqual(sampler.sample(.3),(200*1024,200*1024))
            self.assertEqual(sampler.tree_scans,1)
            sampler.sample(.5)
            self.assertEqual(sampler.tree_scans,2)

    def test_resource_probes_scale_with_workers_not_queued_job_count(self):
        c=copy.deepcopy(self.c)
        c['execution'].update(poll_seconds=.02,idle_timeout_seconds=.06)
        jobs=[dict(self.jobs[0],job_id=f'MOCK_RESOURCE_{k}',instance_id=f'MOCK_{k}',
                   reservation_bytes=(2 if k==0 else 4)*b.GIB,
                   estimated_memory_bytes=(2 if k==0 else 4)*b.GIB,calibration_maximum_bytes=0) for k in range(201)]
        science={'synthetic_test_protocol':True}
        operations={'synthetic_test_operations':True}
        protocol=dict(schema=p.SCHEMA,scientific=science,operational=operations,
                      scientific_sha256=p.object_hash(science),operational_sha256=p.object_hash(operations))
        probes=[]
        def probe(pid):
            probes.append(pid)
            return b.GIB,b.GIB
        def command(job,folder):
            return [sys.executable,str(Path(__file__).with_name('mock_worker.py')),str(folder),'ok','.1']
        with contextlib.redirect_stdout(io.StringIO()):
            code=b.execute_campaign(jobs,c,self.output,protocol,command_factory=command,
                memory_reader=lambda:6*b.GIB,resource_probe=probe)
        self.assertEqual(code,75)
        row=b.read_results(self.output)['MOCK_RESOURCE_0']
        self.assertEqual(len(probes),row['resource_monitor']['samples'])
        self.assertLessEqual(len(probes),math.ceil(row['process_wall_seconds']/c['execution']['poll_seconds'])+2)
        self.assertEqual(len(b.read_results(self.output)),1)

    def test_decoder_and_default_integrality_thresholds_can_disagree(self):
        # A simulated numeric witness, not an actual saved z value or solver call.
        values=[.000005,.999995]
        self.assertTrue(all(abs(v-round(v))<=1e-5 for v in values))
        self.assertFalse(all(abs(v-round(v))<=1e-6 for v in values))
        test_action_big_m=(1+3)*2**(5-1)*4**5*2
        self.assertEqual(test_action_big_m,131072)
        self.assertGreater(test_action_big_m*9e-6,1.)

    def test_saved_error_diagnosis_does_not_reclassify_or_rewrite_results(self):
        folder=self.output/'experiments/results/phase4_extended/jobs'
        folder.mkdir(parents=True)
        row=dict(algorithm='corrected',tests=5,solver_configuration='CPLEX-PaperStyle',status='ERROR',
                 job_id='MOCK__corrected__CPLEX-PaperStyle',instance_id='MOCK',nominal_objective=200.,
                 raw_invalid_test_rows=1,optimality_status='OPTIMAL',termination_reason='INVALID_RECOVERED_POLICY')
        path=folder/(row['job_id']+'.json')
        path.write_text(json.dumps(row))
        original=path.read_bytes()
        result=diagnosis(self.output)
        self.assertEqual(result['findings'][0]['confirmed_stage'],'post_solve_policy_recovery_validation')
        self.assertEqual(path.read_bytes(),original)


class V2Transition(unittest.TestCase):
    # Reuse only fixture helpers; do not rerun inherited legacy tests.
    setUp=migration_fixture.Migration.setUp
    current=migration_fixture.Migration.current
    fixture=migration_fixture.Migration.fixture
    migrate=migration_fixture.Migration.migrate

    def test_v2_transition_retains_results_and_original_protocol(self):
        self.fixture(5)
        self.migrate(apply=True)
        baseline=(self.output/'protocol.json').read_bytes()
        before={str(f.relative_to(self.output)):b.digest(f) for f in (self.output/'jobs').glob('*.json')}
        changed=copy.deepcopy(self.c)
        changed['hardware']['max_concurrent_jobs']=8
        preview=self.migrate(current=self.current(changed))
        self.assertFalse(preview['applied'])
        result=self.migrate(apply=True,current=self.current(changed))
        self.assertTrue(result['applied'])
        self.assertEqual((self.output/'protocol.json').read_bytes(),baseline)
        for name,h in before.items():
            self.assertEqual(b.digest(self.output/name),h)
        p.verify_operational_receipts(self.output)
        self.assertTrue(self.migrate(apply=True,current=self.current(changed))['operational_epoch_already_staged'])

    def test_v2_transition_audits_opaque_timeout_launch_without_inventing_certificate(self):
        self.fixture(1)
        self.migrate(apply=True)
        current=self.current()
        row=dict(self.jobs[1],synthetic_test_record=True,status='TIME_LIMIT',attempted=True,attempt=1,checkpoint_available=False,
            certified_optimal=False,scientific_protocol_sha256=current['scientific_sha256'],
            operational_epoch=current['operational_sha256'])
        path=b.terminal_path(self.output,self.jobs[1])
        b.atomic_json(path,row)
        before=path.read_bytes()
        result=self.migrate(apply=True)
        self.assertEqual(result['statuses'],{'OPTIMAL':1,'TIME_LIMIT':1})
        self.assertEqual(path.read_bytes(),before)
if __name__=='__main__':
    unittest.main(verbosity=2)
