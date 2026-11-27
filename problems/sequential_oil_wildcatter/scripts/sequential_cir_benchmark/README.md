# Combined versus Combined CIR-I campaign

Consolidated `variant=:cir` is recognized by the worker using the separate
`consolidated_job(instance,configuration)` adapter (method `cir`, no bound field).
This does not add jobs to this historical two-variant, two-bound plan. No new
campaign is created by that adapter. Restoring the recorded scientific source
revision is required when reproducing a historical source-fingerprinted campaign.

From the repository root:

```bash
python3 problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/benchmark.py prepare
python3 problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/benchmark.py run
python3 problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/benchmark.py status
python3 problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/benchmark.py resume
python3 problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/report.py
```

The default campaign is `experiments/results/sequential_cir_comparison/20261111_combined_cir_v1`.
An optional positional output directory selects another saved campaign. Prepare
refuses existing output; run/resume validate scientific fingerprints and source
checksums, preserving completed jobs. Interrupted attempts are retried; terminal
failures remain recorded. The source is the immutable 25-instance archive
`experiments/results/sequential_informative_2026_11`. References are copied from
existing exact-reference result fields when available; no DP is executed during
preparation or reporting. Workers independently reevaluate their returned policies.

The unmodified Phase-4 scheduler dynamically launches independent Julia workers:
12 global and 12 per tier, 24 GiB experiment budget, 3 GiB system reserve, existing
growth margins and RSS monitoring, one Julia/BLAS/OpenMP thread. Conservative
per-job fallback estimates are retained. Admission may keep fewer than 12 workers
active. All jobs keep the 3600-second algorithm watchdog, initialization/validation
watchdogs and memory limits. The internal cooperative limit is 3598 seconds,
leaving two seconds for saving before the hard algorithm watchdog. Process wall
time includes startup/warmup and validation, separately from algorithm elapsed.

`run` and `resume` invoke the report automatically after the scheduler returns
and every one of the 100 jobs has a terminal status, including failures/timeouts.
An interruption/resource block with pending jobs does not trigger final reporting.
Manual reporting allows incomplete snapshots and always lists all 100 planned jobs.
Reporting serializes writers, atomically replaces each output, and commits
`report_manifest.json` last with output hashes. Repeating it is safe and does not
edit job records. If reporting fails, running resume with all jobs completed
regenerates it without running those jobs again.

Outputs in the campaign directory:

- `manifest.json`, `selection.json`, `plan.json`: original input identities,
  available references and all 100 frozen job configurations.
- `jobs/*.json`: atomic terminal job records; `attempts/` contains per-attempt
  configs, worker logs and policy/checkpoint files. `logs/locations.json` indexes
  those logs; `scheduler.jsonl` records periodic admission/concurrency events.
- `consolidated_results.csv`: one row for every planned job, including failures.
- `summary_by_M.csv`: 20 groups (size, variant, bound), optimal-only runtime
  means/medians, all-observed/censored means, nodes, memory and available metrics.
- `paired_comparison.csv`: all 50 instance/bound pairs. Speedups and node
  reductions require both jobs to be certified optimal with equal exact objective.
- `cir_diagnostics.csv`: incremental work and dictionary reuse separately;
  unexposed metrics remain missing, including the update/affected denominator.
- `summary.md`, `summary.tex`: runtime, optimality, failures, nodes, primary bound
  comparison, geometric paired speedups with explicit exclusion counts and reuse.

Algorithm elapsed includes compilation remaining after the small synthetic warmup;
compilation, warmup, worker wall time, physical validation and allocations are
recorded separately. Unavailable CIR fields in Combined remain missing. Search
certificate plus exact physical consistency determines optimality; archived
reference equality is additionally required where available. No tolerance changes.

Safe checks, without optimization or scheduling:

```bash
python3 problems/sequential_oil_wildcatter/test/sequential_cir_benchmark.py
julia --startup-file=no -e 'Meta.parseall(read("problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/worker.jl", String)); println("syntax OK")'
```

The tests verify real archived file identities, all 100 configurations, admission
of twelve synthetic low-RSS workers, rejection at thirteen/low memory, and reports
from synthetic optimal/timeout/error records. Scheduler orchestration is mocked.
