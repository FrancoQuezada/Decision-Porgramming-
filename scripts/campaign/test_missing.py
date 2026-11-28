import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

from missing import STUDIES, study_plan
from unittest.mock import patch
import missing
from protocol import digest, fingerprint, signature
from run import configuration, memory_estimate
from scheduler import GIB, ROOT, atomic_json, execute_campaign, read_results, scheduler_lock
from scheduling import admission_details
from consolidate_results import active_results, main_table, merge_results, summary, revalidate_objective, revalidate_sequential_objective, capped_time


class MissingPlanTests(unittest.TestCase):
    @unittest.skipUnless(
        all((ROOT/p).is_file() for p in ("experiments/table3_sequential/frozen_julia1103/instances/j01_m1.toml",
                                         "experiments/phase4/instances/A_m1_i01.toml")),
        "Original inputs are restored separately from the published catalog")
    def test_four_disjoint_studies_and_exact_reference_coverage(self):
        config=configuration()
        keys=set()
        self.assertEqual(config["parallelism"],dict(small_max_jobs=12,medium_max_jobs=8,large_max_jobs=4))
        for number, count, refs in ((1,40,25),(2,40,40),(3,40,40),(4,15,0)):
            jobs,meta=study_plan(number,config)
            self.assertEqual(len(jobs),count)
            self.assertEqual(sum("reference_exact" in j for j in jobs),refs)
            self.assertEqual(meta["study"],number)
            self.assertEqual([j["tests"] for j in jobs],sorted(j["tests"] for j in jobs))
            for job in jobs:
                key=job["problem"],job["method"],job["instance_hash"]
                self.assertNotIn(key,keys)
                keys.add(key)
                self.assertEqual(job["file_sha256"],digest(ROOT/job["instance"]))
                self.assertEqual(job["time_seconds"],3600)
                self.assertLessEqual(job["reservation_bytes"],16*GIB)
        self.assertEqual(len(keys),135)
        self.assertGreater(memory_estimate("ex-ante","rjt",8),memory_estimate("ex-ante","rjt",7))
        self.assertGreater(memory_estimate("sequential","cir",8),memory_estimate("sequential","cir",7))

    def test_master_stops_at_temporarily_blocked_campaign(self):
        with patch.object(missing,"load_plan",return_value={"jobs":[],"config":{}}), \
             patch.object(missing,"validate_inputs"), patch.object(missing,"preflight"), \
             patch.object(missing,"reject_completed_elsewhere"), patch.object(missing,"atomic_json"), \
             patch.object(missing,"repo_state",return_value={}), patch.object(missing,"launch",return_value=75) as launch:
            self.assertEqual(missing.main(["resume","all"]),75)
            self.assertEqual(launch.call_count,1)
            self.assertEqual(launch.call_args.args[0].parent.name,STUDIES[1][0])

    def test_concurrency_mixed_tiers_and_memory(self):
        cfg=configuration()
        make=lambda tier, mem: dict(tier=tier,job_id="j",algorithm="cir",tests=4,reservation_bytes=int(mem*GIB))
        active=lambda tiers, mem: [dict(job=make(t,mem),rss=int(.5*GIB)) for t in tiers]
        for tier,cap in (("small",12),("medium",8),("large",4)):
            j=make(tier,1)
            self.assertTrue(admission_details(j,active([tier]*(cap-1),1),cfg,64*GIB)["admitted"])
            self.assertIn("TIER_PROCESS_CAP", admission_details(j,active([tier]*cap,1),cfg,64*GIB)["reasons"])
        self.assertEqual(admission_details(make("small",1),active(["medium"]*8+["large"]*4,1),
            cfg,64*GIB)["reasons"],["GLOBAL_PROCESS_CAP"])
        self.assertIn("GLOBAL_COMMITTED_MEMORY",admission_details(make("large",9),active(["large"]*2,8),
            cfg,64*GIB)["reasons"])
        self.assertIn("JOB_MEMORY_ESTIMATE_EXCEEDS_LIMIT",admission_details(make("large",17),[],
            cfg,64*GIB)["reasons"])
        self.assertFalse(admission_details(make("medium",1),[],cfg,4*GIB-1)["admitted"])
        self.assertTrue(admission_details(make("medium",1),[],cfg,4*GIB)["admitted"])


class SchedulerLifecycleTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.output=Path(folder.name)
        self.cfg=configuration(seconds=10,workers=1)
        self.cfg["execution"].update(poll_seconds=.01,idle_timeout_seconds=.04)
        plan,_=study_plan(4,self.cfg)
        self.job=plan[0]
        self.protocol=fingerprint(ROOT,self.cfg,[self.job])

    def mock(self, status, delay=0):
        script=('from pathlib import Path; import sys,time; time.sleep(float(sys.argv[3])); '
                '(Path(sys.argv[1])/"result.toml").write_text("status = "+repr(sys.argv[2])+"\\n")')
        return lambda job,folder:[sys.executable,"-c",script,str(folder),status,str(delay)]

    def test_global_lock_rejects_competing_output(self):
        with scheduler_lock():
            with self.assertRaisesRegex(RuntimeError,"global resource lock"):
                execute_campaign([self.job],self.cfg,self.output,self.protocol,self.mock("OPTIMAL"))
        self.assertFalse(read_results(self.output))

    def test_interrupt_resume_and_atomic_attempts(self):
        def interrupt(event):
            if event["event"]=="launched":
                raise KeyboardInterrupt
        self.assertEqual(execute_campaign([self.job],self.cfg,self.output,self.protocol,self.mock("OPTIMAL",2),
            memory_reader=lambda:64*GIB,event_callback=interrupt),130)
        jobdir=self.output/"attempts"/self.job["job_id"]
        attempt=jobdir/"0001/record.json"
        original=attempt.read_bytes()
        self.assertEqual(json.loads(original)["status"],"INTERRUPTED")
        self.assertFalse(list(jobdir.glob("*/running.json")))
        self.assertEqual(execute_campaign([self.job],self.cfg,self.output,self.protocol,self.mock("OPTIMAL"),
            memory_reader=lambda:64*GIB),0)
        self.assertEqual(read_results(self.output)[self.job["job_id"]]["status"],"OPTIMAL")
        self.assertEqual(attempt.read_bytes(), original)
        self.assertTrue((jobdir/"0002/record.json").is_file())
        self.assertFalse(list(self.output.rglob("*.tmp")))

    def test_blocked_work_stays_pending_and_memory_stop_is_terminal(self):
        self.assertEqual(execute_campaign([self.job],self.cfg,self.output,self.protocol,self.mock("OPTIMAL"),
            memory_reader=lambda:3*GIB),75)
        self.assertFalse(read_results(self.output))
        self.assertEqual(execute_campaign([self.job],self.cfg,self.output,self.protocol,self.mock("OPTIMAL",2),
            memory_reader=lambda:64*GIB,resource_probe=lambda _: (17*GIB,17*GIB)),0)
        self.assertEqual(read_results(self.output)[self.job["job_id"]]["status"],"MEMORY_LIMIT")
        original=read_results(self.output)
        self.assertEqual(execute_campaign([self.job],self.cfg,self.output,self.protocol,self.mock("OPTIMAL"),
            memory_reader=lambda:64*GIB),0)
        self.assertEqual(read_results(self.output),original)
        self.assertEqual(execute_campaign([self.job],self.cfg,self.output,self.protocol,self.mock("OPTIMAL"),
            memory_reader=lambda:64*GIB,retry_failed=True),0)
        self.assertEqual(read_results(self.output)[self.job["job_id"]]["attempt"],2)


class ConsolidationTests(unittest.TestCase):
    def test_signed_plan_export_preserves_pending_and_rejects_tampering(self):
        (ROOT/"experiments").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/"experiments") as tmp:
            base=Path(tmp)
            out=base/STUDIES[4][0]/"test"
            cfg=configuration()
            jobs,meta=study_plan(4,cfg)
            protocol=fingerprint(ROOT,cfg,jobs,metadata=meta)
            sha=signature(protocol)
            atomic_json(out/"protocol.json",protocol)
            atomic_json(out/"protocol.sha256.json",{"sha256":sha})
            atomic_json(out/"environment.json",{"code_commit":"test"})
            job=jobs[0]
            attempt=out/"attempts"/job["job_id"]/"0001"
            result=dict(job, status="TIME_LIMIT",certified_optimal=False,attempt=1,attempted=True,
                        scientific_protocol_sha256=sha,operational_epoch=sha,elapsed_censored_seconds=3600)
            path=out/"jobs"/(job["job_id"]+".json")
            atomic_json(path,result)
            atomic_json(attempt/"record.json",result)
            observed=[r for _,_,r in active_results(base)]
            self.assertEqual(len(observed),15)
            self.assertEqual(sum(r["status"]=="PENDING" for r in observed),14)
            self.assertEqual(sum(r["status"]=="TIME_LIMIT" for r in observed),1)
            self.assertEqual(len(merge_results(observed,observed)),15)
            self.assertEqual(sum(r["observed"] for r in summary(observed)),1)
            self.assertIn("pend.",main_table("sequential_oil_wildcatter","informative",observed)[1][-1][-1])
            atomic_json(path,dict(result, status="ERROR"))
            with self.assertRaisesRegex(ValueError,"differs from the saved attempt"):
                list(active_results(base))


class ObjectiveRevalidationTests(unittest.TestCase):
    def test_absolute_objective_tolerance_and_independent_certificate(self):
        source = dict(method="RJT", campaign="extended_original_rjt/test",
                      status="ERROR", termination_reason="OBJECTIVE_POLICY_MISMATCH",
                      native_termination_status="OPTIMAL",
                      feasibility_status="FEASIBLE_EXACT_POLICY", consistent_bounds=True,
                      exact_reference_agreement=True, policy_sha256="policy", source_sha256="source",
                      policy_value_exact="100//1", reference_exact="100//1",
                      nominal_value=100.05, physical_value=100.0,
                      elapsed_seconds=2.5, physical_certified_optimal=False)
        for overrides in (dict(nominal_value=100.11), dict(reference_exact="101//1"),
                          dict(consistent_bounds=False), dict(native_termination_status="TIME_LIMIT"),
                          dict(status="TIME_LIMIT"), dict(policy_sha256=""),
                          dict(exact_reference_agreement=False), dict(termination_reason="INCONSISTENT_BOUND")):
            rejected = dict(source, **overrides)
            before = rejected.copy()
            self.assertFalse(revalidate_objective(rejected))
            self.assertEqual(rejected, before)
        accepted = source.copy()
        self.assertTrue(revalidate_objective(accepted))
        self.assertEqual(accepted["status"], "OPTIMAL")
        self.assertTrue(accepted["physical_certified_optimal"])
        self.assertEqual(accepted["original_validation_status"], "ERROR")
        self.assertEqual(accepted["original_validation_reason"], "OBJECTIVE_POLICY_MISMATCH")
        self.assertEqual(accepted["objective_absolute_tolerance"], 0.1)
        for key in ("source_sha256", "nominal_value", "physical_value", "elapsed_seconds"):
            self.assertEqual(accepted[key], source[key])
        self.assertFalse(revalidate_objective(accepted))
        self.assertEqual(configuration()["tolerances"]["objective_absolute"], 0.1)

    def test_historical_sequential_revalidation_and_capped_times(self):
        source = dict(method="rjt", status="ERROR", termination_reason="OBJECTIVE_POLICY_MISMATCH",
                      raw_status="integer optimal, tolerance", feasibility_status="FEASIBLE_EXACT_POLICY",
                      policy_sha256="policy", source_sha256="source", instance_sha256="input",
                      policy_value_exact="100//1", lower_bound=100., upper_bound=100.05,
                      physical_value=100., elapsed_seconds=12., physical_certified_optimal=False)
        ref = dict(method="cir", status="OPTIMAL", physical_certified_optimal=True,
                   policy_value_exact="100//1", source_sha256="independent")
        for changes in (dict(upper_bound=100.11), dict(policy_value_exact="101//1"),
                        dict(raw_status="time limit"), dict(termination_reason="INCONSISTENT_BOUND")):
            self.assertFalse(revalidate_sequential_objective(dict(source, **changes), {"input": ref}))
        self.assertFalse(revalidate_sequential_objective(source.copy(), {}))
        row = source.copy()
        self.assertTrue(revalidate_sequential_objective(row, {"input": ref}))
        self.assertEqual(row["status"], "OPTIMAL")
        self.assertEqual(row["revalidation_reference_sha256"], "independent")
        self.assertNotIn("nominal_value", row)
        self.assertEqual(capped_time(row), 12.)
        self.assertEqual(capped_time(dict(status="TIME_LIMIT", time_limit_seconds="3600")), 3600.)
        self.assertIsNone(capped_time(dict(status="MEMORY_LIMIT", elapsed_seconds=200)))
        self.assertIsNone(capped_time(dict(status="SKIPPED_RESOURCE")))
