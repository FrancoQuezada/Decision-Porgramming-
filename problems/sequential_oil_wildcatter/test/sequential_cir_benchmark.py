"""Static and synthetic-record checks only: never start a scheduler or Julia."""
import csv
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
HERE=ROOT/'problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark'
sys.path.insert(0,str(HERE))
import report as R
B=R.B

class InfrastructureTests(unittest.TestCase):
    def test_archived_plan_and_twelve_caps(self):
        chosen=B.selection(B.SOURCE); c=B.configuration(B.SOURCE,B.DEFAULT); jobs=B.jobs_for(chosen,c)
        self.assertEqual(len(jobs),100); self.assertEqual(len({j['job_id'] for j in jobs}),100)
        self.assertEqual(c['hardware']['max_concurrent_jobs'],12)
        self.assertTrue(all(v==12 for v in c['parallelism'].values()))
        self.assertEqual(c['execution']['target_concurrent_jobs'],12)
        self.assertEqual(c['hardware']['global_experiment_ram_gib'],24)
        self.assertEqual(c['hardware']['threads_per_job'],1)
        self.assertEqual(c['limits']['time_seconds'],3600)
        for i in chosen:
            group=[j for j in jobs if j['instance_id']==i['instance_id']]
            self.assertEqual(len(group),4)
            self.assertEqual(len({j['file_sha256'] for j in group}),1)
        # Admission is evaluated on synthetic active workers only.
        active=[]
        for job in jobs[:12]:
            admission=B.scheduler.admission_details(job,active,c,64*1024**3)
            self.assertTrue(admission['admitted'],admission)
            active.append(dict(job=job,rss=64*1024**2,peak=64*1024**2))
        self.assertFalse(B.scheduler.admission_details(jobs[12],active,c,64*1024**3)['admitted'])
        self.assertFalse(B.scheduler.admission_details(jobs[0],[],c,1024**3)['admitted'])
        consolidated=B.consolidated_job(chosen[0],c)
        self.assertEqual(consolidated['method'],'cir')
        self.assertEqual(consolidated['variant'],'cir')
        self.assertNotIn('bound',consolidated)
        self.assertTrue(consolidated['job_id'].endswith('__cir'))

    def test_synthetic_reporting_and_automatic_completion(self):
        chosen=B.selection(B.SOURCE); c=B.configuration(B.SOURCE,B.DEFAULT); jobs=B.jobs_for(chosen,c)
        saved={j['job_id']:dict(j,status='OPTIMAL',certified_optimal=True,objective_exact='1//1',
            elapsed=2 if j['variant']=='combined' else 1,visited=20 if j['variant']=='combined' else 10,
            root_upper_bound='2//1',root_lower_bound='1//1',
            **({'cir':dict(messages_recomputed=3,messages_reused=9,cache_hits=0,cache_misses=3)}
               if j['variant']=='combined_cir' else {})) for j in jobs}
        saved[jobs[0]['job_id']].update(status='TIME_LIMIT',certified_optimal=False)
        saved[jobs[1]['job_id']].update(status='ERROR',certified_optimal=False)
        records,groups,pairs,diagnostics=R.consolidate(jobs,saved)
        self.assertEqual(len(records),100); self.assertEqual(len(groups),20); self.assertEqual(len(pairs),50)
        self.assertEqual(sum(g['timeouts'] for g in groups),1)
        self.assertEqual(sum(g['failures'] for g in groups),1)
        self.assertTrue(all(p['speedup']==2 for p in pairs if p['comparable']))
        self.assertTrue(all(p['speedup'] is None for p in pairs if not p['comparable']))
        self.assertNotIn('cir_cache_hits',records[0])
        self.assertTrue(B.terminal_complete(jobs,saved))
        self.assertFalse(B.terminal_complete(jobs,{**saved,jobs[0]['job_id']:dict(status='INTERRUPTED')}))
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)
            (output/'protocol.json').write_text(json.dumps(dict(scientific={})))
            with patch.object(B,'load',return_value=(c,chosen,jobs)),patch.object(B,'current_protocol',return_value=dict(scientific={})),patch.object(B.scheduler,'read_results',return_value=saved):
                R.report(output); before=(output/'summary.md').read_bytes(); R.report(output)
                self.assertEqual(before,(output/'summary.md').read_bytes())
                with (output/'consolidated_results.csv').open() as stream:
                    self.assertEqual(len(list(csv.DictReader(stream))),100)
                with patch.object(B,'generate_report') as reporting:
                    self.assertTrue(B.consolidate_if_complete(output,jobs)); reporting.assert_called_once()
                with patch.object(B.scheduler,'read_results',return_value={}),patch.object(B,'generate_report') as reporting:
                    self.assertFalse(B.consolidate_if_complete(output,jobs)); reporting.assert_not_called()
                # Exercise run/resume's orchestration with the scheduler mocked.
                # No real execute_campaign implementation is called.
                with patch.object(B.scheduler,'execute_campaign',return_value=0) as execute,patch.object(B,'generate_report') as reporting:
                    self.assertEqual(B.run(output),0)
                    execute.assert_called_once(); reporting.assert_called_once()

if __name__=='__main__': unittest.main()
