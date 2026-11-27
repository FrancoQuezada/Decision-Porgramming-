"""No optimizers, workers or real scheduler calls: static and synthetic tests."""
import csv
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
HERE=ROOT/'problems/sequential_oil_wildcatter/scripts/sequential_cir_consolidated'
spec=importlib.util.spec_from_file_location('cir_consolidated_test_report',HERE/'report.py')
R=importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
B=R.B

@unittest.skipUnless((B.HISTORY/'manifest.json').is_file(), 'requires historical CIR-I observations')
class ConsolidatedInfrastructure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files=list((B.HISTORY/'jobs').glob('*.json'))+[B.HISTORY/n for n in ('manifest.json','protocol.json','configuration.json')]
        cls.before={str(p):B.digest(p) for p in cls.files}
        cls.chosen,cls.history,cls.hashes=B.historical_selection(B.SOURCE,B.HISTORY)
        cls.c=B.D.configuration(B.SOURCE,B.DEFAULT); cls.jobs=B.jobs_for(cls.chosen,cls.c)

    @classmethod
    def tearDownClass(cls):
        assert cls.before=={str(p):B.digest(p) for p in cls.files},'historical artifacts changed'

    def test_plan_identity_references_and_admission(self):
        self.assertEqual(len(self.chosen),25); self.assertEqual(len(self.history),50)
        self.assertEqual(len(self.jobs),25); self.assertEqual(len({j['job_id'] for j in self.jobs}),25)
        self.assertEqual(sum('reference_exact' in i for i in self.chosen),25)
        for j in self.jobs:
            self.assertEqual(j['variant'],'cir'); self.assertNotIn('bound',j)
            self.assertEqual(j['max_rows'],100_000)
            self.assertEqual(sum(r['instance_hash']==j['instance_hash'] for r in self.history),2)
        c=self.c
        self.assertEqual(c['hardware']['max_concurrent_jobs'],12)
        self.assertEqual(c['execution']['target_concurrent_jobs'],12)
        self.assertEqual(c['hardware']['global_experiment_ram_gib'],24)
        self.assertEqual(c['hardware']['threads_per_job'],1)
        self.assertEqual(c['limits']['time_seconds'],3600)
        for tier in ('small','medium','large'):
            self.assertEqual(c['parallelism'][tier+'_max_jobs'],12)
            job=next(j for j in self.jobs if j['tier']==tier); active=[]
            for _ in range(12):
                self.assertTrue(B.scheduler.admission_details(job,active,c,64*1024**3)['admitted'])
                active.append(dict(job=job,rss=64*1024**2))
            self.assertFalse(B.scheduler.admission_details(job,active,c,64*1024**3)['admitted'])
        self.assertFalse(B.scheduler.admission_details(self.jobs[0],[],c,1024**3)['admitted'])
        # Static inspection of worker forwarding; never execute its Julia body.
        source=(ROOT/'problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/worker.jl').read_text()
        self.assertIn('bound===nothing || error',source)
        self.assertIn('max_rows=get(job,"max_rows",typemax(Int))',source)

    def synthetic(self):
        old=[]; saved={}
        for r in self.history:
            old.append(dict(r,status='OPTIMAL',certified_optimal=True,objective_exact='1//1',
                elapsed=4 if r['bound']=='full_information' else 2,visited=20,expanded=9,pruned=11))
        for job in self.jobs:
            saved[job['job_id']]=dict(job,status='OPTIMAL',certified_optimal=True,objective_exact='1//1',
                elapsed=1,visited=20,expanded=9,pruned=11,cir=dict(initial_state_time=.1,messages_recomputed=10,cache_hits=0))
        saved[self.jobs[0]['job_id']].update(status='TIME_LIMIT',certified_optimal=False)
        saved[self.jobs[1]['job_id']].update(status='MEMORY_LIMIT',certified_optimal=False)
        saved[self.jobs[2]['job_id']]['objective_exact']='2//1'
        saved[self.jobs[3]['job_id']]['visited']=21
        old[8].update(status='ERROR',certified_optimal=False)
        return saved,old

    def test_synthetic_comparisons_and_missing_metrics(self):
        saved,old=self.synthetic()
        records,allrows,groups,pairs,speeds,trees=R.consolidate(self.jobs,saved,old)
        self.assertEqual((len(records),len(allrows),len(groups),len(pairs)),(25,75,15,25))
        self.assertEqual(len(speeds),10); self.assertEqual(len(trees),10)
        self.assertEqual(sum(g['timeouts'] for g in groups),1)
        self.assertEqual(sum(g['failures'] for g in groups),2)
        self.assertIsNone(pairs[0]['cir_i_fi_speedup'])
        self.assertIsNone(pairs[2]['cir_i_fi_speedup'])
        self.assertEqual(pairs[3]['cir_i_fi_speedup'],4)
        self.assertEqual(pairs[3]['cir_i_legacy_speedup'],2)
        self.assertFalse(pairs[3]['cir_i_fi_tree_counts_equal'])
        self.assertEqual(pairs[3]['cir_i_fi_visited_delta_cir_minus_history'],1)
        self.assertIsNone(groups[0]['mean_cir_initial_state_time'])
        self.assertEqual(sum(t['different'] for t in trees),2)
        partial=dict(saved); partial.pop(self.jobs[-1]['job_id'])
        records,*_=R.consolidate(self.jobs,partial,old)
        self.assertEqual(records[-1]['status'],'NOT_RUN')

    def test_reporting_idempotency_and_automatic_hook_with_mock_scheduler(self):
        saved,history=self.synthetic(); m=dict(history_files=self.hashes)
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)
            (output/'protocol.json').write_text(json.dumps(dict(scientific={})))
            with patch.object(B,'load',return_value=(self.c,self.chosen,self.jobs,history,m)),patch.object(B,'current_protocol',return_value=dict(scientific={})),patch.object(B.scheduler,'read_results',return_value=saved):
                R.report(output); before=(output/'summary.md').read_bytes(); R.report(output)
                self.assertEqual(before,(output/'summary.md').read_bytes())
                with (output/'consolidated_results.csv').open() as stream:
                    self.assertEqual(len(list(csv.DictReader(stream))),25)
                # Both CLI run and resume call this identical orchestrator.
                with patch.object(B.scheduler,'execute_campaign',return_value=0) as scheduler,patch.object(B,'generate_report') as report:
                    self.assertEqual(B.run(output),0); scheduler.assert_called_once(); report.assert_called_once()
                with patch.object(B.scheduler,'read_results',return_value={}),patch.object(B,'generate_report') as report:
                    self.assertFalse(B.consolidate_if_complete(output,self.jobs)); report.assert_not_called()
                interrupted={**saved,self.jobs[0]['job_id']:dict(status='INTERRUPTED')}
                with patch.object(B.scheduler,'read_results',return_value=interrupted),patch.object(B,'generate_report') as report:
                    self.assertFalse(B.consolidate_if_complete(output,self.jobs)); report.assert_not_called()

if __name__=='__main__': unittest.main()
