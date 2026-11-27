# Consolidated CIR: 25 new jobs versus 50 historical CIR-I records

Run from the repository root. The actual prepared directory is
`experiments/results/sequential_cir_consolidated/20261112_v1`.

```bash
# Prepare only (already performed; refuses an existing directory).
python3 problems/sequential_oil_wildcatter/scripts/sequential_cir_consolidated/benchmark.py prepare

# Manually launch all 25 jobs.
python3 problems/sequential_oil_wildcatter/scripts/sequential_cir_consolidated/benchmark.py run \
  experiments/results/sequential_cir_consolidated/20261112_v1

# Resume interrupted attempts; terminal results, including failures, are retained.
python3 problems/sequential_oil_wildcatter/scripts/sequential_cir_consolidated/benchmark.py resume \
  experiments/results/sequential_cir_consolidated/20261112_v1

watch -n 5 'python3 problems/sequential_oil_wildcatter/scripts/sequential_cir_consolidated/benchmark.py status experiments/results/sequential_cir_consolidated/20261112_v1'

# Regenerate saved-record-only reports (also supports a partial snapshot).
python3 problems/sequential_oil_wildcatter/scripts/sequential_cir_consolidated/report.py \
  experiments/results/sequential_cir_consolidated/20261112_v1
```

Only `variant=:cir` is executed, with `max_rows=100_000`, no `bound` keyword and
the unchanged default root certificate. The 25 inputs are the original exact
rational files in `experiments/results/sequential_informative_2026_11`.
Preparation verifies the original manifest and every instance file hash, selects
five distinct instances for each size 1..5, and copies available exact objective
references. The 50 historical `combined_cir` FI/Legacy records from
`experiments/results/sequential_cir_comparison/20261111_combined_cir_v1` match the
original IDs, seeds, sizes and physical/file hashes. Their exact objectives give
references for all 25 inputs. Historical results are never executed or edited.

The new manifest records hashes of the original instance manifest, historical
manifest/protocol/configuration and all 50 selected terminal records. `history.json`
is a local frozen copy of those records, itself hashed in the manifest. Resume
and reporting verify the immutable inputs and historical files. Scientific
fingerprints protect instances, algorithm sources, bounds/tolerances, warmup,
thread counts, time limit, historical comparison and `max_rows`; operational
concurrency retains the existing distinct fingerprint namespace. Reproducing an
older source-fingerprinted campaign requires its original scientific revision;
this campaign creates its own protocol and never rewrites an old protocol.

The existing Phase-4 Linux process scheduler is reused, including exclusive
scheduler locking, dynamic dispatch, process-tree RSS monitoring, resource
admission, system reserves, watchdogs, crash recovery, atomic terminal JSON and
resumability. Limits are 12 globally and 12 for small/medium/large tiers, a 24 GiB
worker budget, a 3 GiB system reserve, unchanged growth margins and conservative
fallback reservations. Memory availability can reduce actual concurrency. Julia,
BLAS and OpenMP computation threads remain one per process. The algorithm's
hard wall-clock watchdog is 3600 seconds, with a cooperative limit of 3598 seconds
for saving; existing initialization (600 s) and validation (300 s) watchdogs
are separate. Worker lifetime includes startup, warmup and validation and can
therefore exceed algorithm elapsed. No new scheduler or optimizer is introduced.

The worker is a thin wrapper around the existing CIR worker. All existing
objective/LB/UB, compilation, B&B, memory/allocation and nested CIR diagnostics
are recorded without adding mathematical instrumentation. Missing measurements
remain missing. `cir_initial_state_time` is available in the consolidated code;
historical records lacking it are left blank, never inferred as zero.

After either run or resume returns, reports are automatically generated only
when **all 25 jobs have terminal states**, including errors, timeouts and memory
failures. Pending/interrupted jobs prevent final consolidation. Report generation
can be repeated, serializes writers, atomically replaces each output and writes
`report_manifest.json` last with all output hashes. If reporting is interrupted,
manual reporting or resume with every job completed regenerates it without
rerunning those jobs.

Campaign artifacts:

- `manifest.json`, `selection.json`, `plan.json`, `job_configurations/*.json`:
  reproducible identities and exactly 25 bound-free job configurations.
- `history.json`: the 50 read-only historical comparison records.
- `jobs/*.json`: terminal records; `attempts/`: per-attempt logs, configs and
  checkpoints/policies. `logs/locations.json` indexes log locations;
  `scheduler.jsonl` contains progress, memory admission and concurrency events.
- `consolidated_results.csv`: all 25 new jobs, including unavailable/failed jobs.
- `comparison_results.csv`: those 25 plus the 50 historical records.
- `summary_by_M.csv`: 15 size/configuration groups, optimal/failed/timeout/missing
  counts, optimal-only and all-observed runtime means/medians, peak RSS and all
  available overhead/message statistics.
- `paired_comparison.csv`: 25 wide paired rows with FI/Legacy/CIR statuses,
  exact values, runtimes, nodes, memory and message/cache measurements; both
  speedups and visited/expanded/pruned differences are explicit.
- `paired_speedups_by_M.csv`: geometric mean speedups, valid counts and exclusions.
- `search_tree_equivalence.csv`: equal/different/unavailable aggregate tree counts.
- `summary.md`, `summary.tex`: four publication tables (runtime/optimality/memory,
  paired speedups, tree-count comparison and computational overhead).

Speedups require certified optimal solutions with equal exact objectives and
positive measured runtimes. Unsuccessful/incomplete pairs remain visible.
Equal visited/expanded/pruned totals support consistency but do not prove
identical traversal. Historical process scheduling, machine load and JIT/order
effects prevent isolating the causal effect of removing bound computations from
elapsed time alone. U/L versus U/L/C changes message-count units; incremental
retained positions, cache hits and seconds are reported separately. Allocation
bytes are not peak RSS; process RSS includes warmup/compilation. No inferred
speedup or missing initialization measurement is fabricated.

Safe validation commands (no optimization or scheduling):

```bash
python3 problems/sequential_oil_wildcatter/test/sequential_cir_consolidated_benchmark.py
julia --startup-file=no -e 'Meta.parseall(read("problems/sequential_oil_wildcatter/scripts/sequential_cir_consolidated/worker.jl",String)); Meta.parseall(read("problems/sequential_oil_wildcatter/scripts/sequential_cir_benchmark/worker.jl",String)); println("worker syntax OK")'
```

Static tests validate all input identities, 25 reference values, job settings and
admission of twelve synthetic low-RSS workers in each tier while rejecting a
thirteenth or insufficient memory. Synthetic report tests include successful,
timed-out, memory-failed, historically failed, objective-mismatched and incomplete
pairs; flag tree-count differences, check missing initialization and idempotency,
and mock the scheduler to verify automatic consolidation. Hashes of all 100
historical job records and campaign metadata are unchanged by these checks.
