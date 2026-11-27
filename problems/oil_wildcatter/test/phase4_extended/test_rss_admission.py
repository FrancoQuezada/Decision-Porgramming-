"""Targeted RSS/10-worker tests. Only synthetic Python workers are launched."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/'problems/oil_wildcatter/scripts/phase4_extended'))
import benchmark as b


class RSSAdmission(unittest.TestCase):
    def setUp(self):
        self.c=b.load_config(b.CONFIG)
        self.c['execution'].update(poll_seconds=.01,idle_timeout_seconds=.04)
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out=Path(self.tmp.name)
        self.jobs=[dict(job_id=f'MOCK_RSS_{i}',instance_id=f'MOCK_{i}',algorithm='corrected',tests=6,
                       tier='large',solver_configuration='CPLEX-PaperStyle',reservation_bytes=6*b.GIB,
                       calibration_maximum_bytes=int(2.45*b.GIB)) for i in range(14)]
        science={'synthetic_test_protocol':True}
        operations={'synthetic_test_operations':True}
        self.protocol=dict(schema=b.campaign_protocol.SCHEMA,scientific=science,operational=operations,
            scientific_sha256=b.campaign_protocol.object_hash(science),
            operational_sha256=b.campaign_protocol.object_hash(operations))

    def run_mock(self,jobs,available=128*b.GIB):
        events=[]
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            code=b.execute_campaign(jobs,self.c,self.out,self.protocol,
                command_factory=lambda job,folder:[sys.executable,str(Path(__file__).with_name('mock_worker.py')),
                                                   str(folder),'ok','1'],  # Keep early mock workers alive through admission.
                memory_reader=lambda:available,resource_probe=lambda pid:(int(1.9*b.GIB),int(1.9*b.GIB)),
                event_callback=events.append)
        return code,events,output.getvalue()

    def test_ninth_worker_rss_allows_tenth_without_six_gib_reservations(self):
        active=[dict(job=self.jobs[0],rss=int(1.9*b.GIB)) for _ in range(9)]
        d=b.admission_details(self.jobs[9],active,self.c,12*b.GIB)
        self.assertTrue(d['admitted'])
        self.assertAlmostEqual(d['active_unresident_reservations_bytes']/b.GIB,9*.125)
        self.assertLess(d['committed_bytes'],21*b.GIB)

    def test_headroom_and_global_memory_still_block_unsafe_tenth(self):
        active=[dict(job=self.jobs[0],rss=int(1.9*b.GIB)) for _ in range(9)]
        d=b.admission_details(self.jobs[9],active,self.c,3.5*b.GIB)
        self.assertIn('AVAILABLE_MEMORY_HEADROOM',d['reasons'])
        self.assertGreater(d['deficit_bytes'],0)
        active=[dict(job=self.jobs[0],rss=int(2.7*b.GIB)) for _ in range(9)]
        self.assertIn('GLOBAL_COMMITTED_MEMORY',b.admission_details(self.jobs[9],active,self.c,100*b.GIB)['reasons'])

    def test_reaches_ten_caps_at_twelve_and_never_repeats_completed_jobs(self):
        self.run_mock([])
        saved=b.terminal_path(self.out,self.jobs[0])
        b.atomic_json(saved,dict(self.jobs[0],status='OPTIMAL',synthetic_test_record=True))
        original=saved.read_bytes()
        code,events,_=self.run_mock(self.jobs)
        self.assertEqual(code,0)
        launches=[e for e in events if e['event']=='launched']
        self.assertGreaterEqual(max(e['concurrency'] for e in launches),10)
        self.assertLessEqual(max(e['concurrency'] for e in launches),12)
        self.assertNotIn(self.jobs[0]['job_id'],{e['job_id'] for e in launches})
        self.assertEqual(saved.read_bytes(),original)
        before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.out/'jobs').glob('*.json')}
        self.assertFalse(any(e['event']=='launched' for e in self.run_mock(self.jobs)[1]))
        self.assertEqual(before,{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.out/'jobs').glob('*.json')})

    def test_unreachable_target_reports_exact_condition_and_leaves_pending(self):
        code,events,output=self.run_mock(self.jobs[:10],3.25*b.GIB)
        self.assertEqual(code,75)
        failures=[e for e in events if e['event']=='target_concurrency_unmet']
        self.assertTrue(failures)
        self.assertIn('TARGET_CONCURRENCY_UNMET',output)
        self.assertIn('AVAILABLE_MEMORY_HEADROOM',output)
        self.assertIn('deficit=',output)
        self.assertFalse(any(e['event']=='launched' for e in events))
        self.assertEqual(b.job_states(self.jobs[:10],self.out)['pending'],10)


if __name__=='__main__':
    unittest.main(verbosity=2)
