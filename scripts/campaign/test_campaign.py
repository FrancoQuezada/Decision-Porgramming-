"""Run with python3 -m unittest discover -s scripts/campaign -p 'test_*.py'."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

from protocol import fingerprint
from run import configuration, jobs_for, command_for_job
from scheduler import GIB, ROOT, execute_campaign, read_results


class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name)
        self.config = configuration(10, 1)
        self.config["execution"]["poll_seconds"] = .01
        self.jobs = jobs_for("sequential", "informative", ["cir"], 1, 1, self.config)
        self.protocol = fingerprint(ROOT, self.config, self.jobs)

    def test_cir_plan_and_commands_have_no_external_dependency(self):
        self.assertEqual(len(self.jobs), 5)
        for job in self.jobs:
            self.assertEqual(job["method"], "cir")
            self.assertNotIn("bound", job)
            self.assertNotIn("reference_exact", job)
            self.assertIn(f"--project={ROOT}", command_for_job("julia", job, self.output))
        self.assertFalse(any(name.startswith("environments/cplex") for name in self.protocol["source_hashes"]))

    def test_scheduler_validates_protocol_and_preserves_completed_job(self):
        # The mock commits a terminal record without a mathematical solve.
        job = self.jobs[0]
        def mock(_, folder):
            code = 'import sys; from pathlib import Path; (Path(sys.argv[1])/"result.toml").write_text(\'status = "OPTIMAL"\\ncertified_optimal = true\\n\')'
            return [sys.executable, "-c", code, str(folder)]
        self.assertEqual(execute_campaign([job], self.config, self.output, self.protocol,
                                          mock, memory_reader=lambda: 64*GIB), 0)
        path = self.output/"jobs"/(job["job_id"]+".json")
        self.assertEqual(json.loads(path.read_text())["status"], "OPTIMAL")
        original = path.read_bytes()
        def forbidden(*_):
            self.fail("worker launched again")
        self.assertEqual(execute_campaign([job], self.config, self.output, self.protocol,
                                          forbidden, memory_reader=lambda: 64*GIB), 0)
        self.assertEqual(original, path.read_bytes())
        changed = copy.deepcopy(self.protocol)
        changed["config"]["limits"]["time_seconds"] = 1
        with self.assertRaisesRegex(ValueError, "protocol changed"):
            execute_campaign([job], self.config, self.output, changed, forbidden)
        self.assertEqual(len(read_results(self.output)), 1)

    def test_scheduler_records_resource_exclusion(self):
        job = dict(self.jobs[0], reservation_bytes=17*GIB)
        protocol = fingerprint(ROOT, self.config, [job])
        def forbidden(*_):
            self.fail("excluded worker launched")
        result = execute_campaign([job], self.config, self.output, protocol,
                                  forbidden, memory_reader=lambda: 64*GIB)
        self.assertEqual(result, 0)
        row = read_results(self.output)[job["job_id"]]
        self.assertEqual(row["status"], "SKIPPED_RESOURCE")
        self.assertFalse(row["attempted"])


if __name__ == "__main__":
    unittest.main()
