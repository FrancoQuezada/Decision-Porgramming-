# Extended Oil Wildcatter benchmark: original preparation methodology

**2026-11-02 update:** scheduling and resume instructions are now in
the local scheduler migration guide (`local_archive/documentation/phase4_extended_scheduler_migration.md`).
The current configuration allows up to twelve processes with method-specific
memory reservations and 4 GiB available-memory headroom. Existing v1 campaigns
must use the explicit migration before resuming. The 4/2/1 caps and strict
operational-fingerprint rule described below are retained as the original
2026-10-31 preparation protocol, not the current scheduler behavior.

Prepared on 2026-10-31. **No optimization instances, pilot, warm-up solves or
performance experiments were run during this preparation.** There are no new
computational results. Infrastructure tests use synthetic Python processes in
temporary directories. The existing correctness suite was preserved and was not
rerun because it invokes optimization algorithms.

The primary comparison is the existing source-derived **RDP-Corrected / CPLEX
versus exact probing IR-B&B**. RDP-Original is retained as a diagnostic of the
pinned defective source model. No solver, formulation, branching, oracle or
cache implementation under `src/` was changed. This remains the passive,
ex-ante Oil Wildcatter specialization, not a general exact algorithm for DP.

## Inputs and deterministic selection

Both datasets have **N=5 instances per size, M=1,...,8**: 40 original and 40
informative snapshots. The manifest is
[`manifest.json`](../scripts/config/phase4_extended/manifest.json), with separate
``original.csv`` (local) and
``informative.csv`` (local) seed lists.

Campaign A selects rows 1–5 of each supplied original seed file, using the frozen
Phase-4 `A_m<M>_i<index>` snapshots. They have the already audited identical
geological/report rows and uninformative tests; no generator or data is repaired.

| M | Original seeds, in upstream row order |
|---|---|
| 1 | 312150, 312828, 312845, 312861, 312877 |
| 2 | 312759, 312266, 312283, 312298, 312315 |
| 3 | 312087, 312706, 312726, 312747, 312768 |
| 4 | 312923, 312432, 312480, 312541, 312597 |
| 5 | 312913, 312718, 312011, 312677, 312919 |
| 6 | 312048, 312545, 312874, 312612, 312831 |
| 7 | 312565, 311968, 312417, 312648, 312151 |
| 8 | 341196, 340407, 340596, 340980, 340294 |

Campaign B uses only the existing Phase-4 `standard` profile, seeds
**7, 19, 29, 41, 53** at every size. It has three oil states, three geological
states and three selected-test reports, plus N/A for skipped tests. Its existing
generator option is `accuracy=.8`. No `accurate`, `expensive`, `two_state` or
`four_state` cases enter these primary tables. These are independent informative
instances, not paper instances or a correction of the original random stream.

All 80 inputs already exist in `experiments/phase4/inputs.tar.gz`; no new inputs
were generated. `prepare` restores only missing selected files and raw original
snapshots, without overwriting existing data. It checks extracted files against
the archive and raw-input hashes against Phase-4 metadata. It serializes the
selection and SHA-256 hashes. Each worker reloads the same canonical rational
snapshot; MILPs use its Float64 image. File and canonical hashes are recorded.
The original Float64 snapshots remain available for source diagnostics.

Each input has five planned method executions:

1. RDP-Original / CPLEX-PaperStyle.
2. RDP-Original / CPLEX-Default.
3. RDP-Corrected / CPLEX-PaperStyle.
4. RDP-Corrected / CPLEX-Default.
5. Existing exact IR-B&B.

This gives **400 unique jobs** before any resource exclusions. IR-B&B runs once
per instance, and the same saved record is referenced in both solver tables.
Previous Phase-4 measurements are never imported as new results.

## Manual commands

Run from the repository root. Julia 1.11.7 and the existing locked
`environments/cplex` project are used for workers. CPLEX 22.1.1 and its license
must already be installed as described in [cplex_environment.md](../../../docs/cplex_environment.md).
The previous recorded installation/license checks were not repeated here.

The CLI uses Python 3.10+ for Linux process control and reports. Python 3.11+
has built-in TOML reading; Python 3.10 additionally needs `toml`. Reports need
Matplotlib. Exact Python package pins used for the infrastructure tests are in
[`requirements.txt`](../scripts/phase4_extended/requirements.txt). The root
Julia Project/Manifest and the CPLEX environment locks are unchanged.

Safe preparation and inspection commands (no optimization):

```bash
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl prepare
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl plan
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl status
```

**Only the user launches the following experimental commands.** They all use the
same execution protocol and result directory:

```bash
# M=1,2,3: up to four independent processes
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl run --tier small

# M=4: up to two independent processes
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl run --tier medium

# M=5,6,7,8: one process at a time
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl run --tier large

# Resume all pending/interrupted work, preserving completed executions
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl resume

# Or resume one tier
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl resume --tier small
```

`run` and `resume` call the same scheduler. They skip existing completed records;
there is no separate sequential timing-validation mode, pilot or repetition
campaign. `run` without `--tier` schedules all sizes under the same caps. To
retry recorded infrastructure errors, explicitly add `--retry-failed`; previous
attempts remain archived. Completed timeouts, memory-limit stops, observed OOMs
and resource exclusions are retained as experimental outcomes, not silently
retried. A materially different protocol requires a new output directory.

Afterward, or while inspecting completed checkpoints:

```bash
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl status
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl summarize
```

The Python entrypoint supports the same commands. `--config path/to/config.toml`
selects another editable configuration. `DP_BENCHMARK_PYTHON` selects Python for
the Julia wrapper; the wrapper passes its own Julia executable to the scheduler.

## Scheduling, threads and memory

[`config.toml`](../scripts/config/phase4_extended/config.toml) contains the hardware,
parallelism, budgets, reservations, estimates, timing limits, paths and numerical
tolerances. The defaults reflect the i7-1260P, 16 logical processors and 32 GB
workstation. A validator permits lowering resource limits and refuses increasing
the mandatory caps above 4/2/1, 24 GiB globally or 16 GiB per job.

All jobs use dedicated OS processes, one planned job per process. There are no
persistent measured caches or models. Julia, BLAS, OpenMP and MKL environment
thread limits are one; Julia receives `--threads=1`, BLAS is set to one, and both
CPLEX configurations specify one optimization thread. Initialization, loading,
warm-up and validation also occupy a scheduler slot and memory reservation.
For mixed tiers, the most restrictive active tier determines the concurrency cap.

Initial reservations are 2 GiB for M<=3, 6 GiB for M=4 and 16 GiB for M>=5.
Admission uses the larger of the reservation and the RDP memory estimate. Before
every launch it checks:

- The configured global/tier process caps.
- The sum of `max(reservation, current RSS)` for active workers plus the new job.
- Linux `MemAvailable`, leaving 8 GiB available to other activity plus the
  unresident portion of existing reservations and the new reservation.
- The new job's estimated requirement against per-job/global limits.

The scheduler never starts multiple large jobs together. Temporary resource
shortages leave jobs queued and emit periodic notices; Ctrl-C safely leaves the
remaining jobs pending. Estimates exceeding a configured budget produce
`SKIPPED_RESOURCE`, with `attempted=false`, not a solver failure or an OOM.

There is **no 100,000-variable cutoff**. The size formulas are the existing
`paper_model_size` formulas, reproduced without model construction in the
scheduler. With report-axis size R, y=2(2R)^M and v=y+2R^M+2M. Corrected estimated
matrix summands are (M+2)y; Original uses 2R^(2M)+(M+1)y, reflecting its defective
drilling groups. Corrected R=selected reports+1; Original R=geological states.
Estimated bytes are:

```text
1.25 * (0.75 GiB + 768*v + 32*matrix_summands + 16*y)
```

These configurable coefficients are conservative scheduling assumptions, not
measured predictions or proven memory lower bounds. Default estimates allow
corrected M=6/7 models to be attempted and exclude corrected M=8; this is an
unmeasured resource decision. Adjust coefficients only with justified evidence,
and record a new protocol/output directory if they change after execution.

The parent samples process-tree RSS and high-water marks every 50 ms. Completed
Julia workers also save `Sys.maxrss()`, including startup and native allocations.
The recorded peak is the larger observed sample/high-water mark. Total Julia
allocated bytes is a different, cumulative metric. An RSS or global-budget limit
triggers SIGTERM to the process group and SIGKILL after a configurable three-second
grace, followed by reaping and cleanup. Limit enforcement is sampled, so transient
overshoot is possible; it is not an instantaneous kernel/cgroup memory fence.
No memory estimate is a guarantee against host OOM. `MEMORY_LIMIT` and
`GLOBAL_MEMORY_LIMIT` are deliberate monitored stops. `OUT_OF_MEMORY` is used
only when Julia explicitly reports an allocation failure. An unexplained signal
exit remains `WORKER_EXIT` with its return code; SIGKILL alone is not evidence
of OOM. If no checkpoint survives, unfinished counters and bounds stay missing.

## CPLEX configurations and source audit

The supplied arXiv:2601.08460v2 PDF, Table 1 and Tables 6/7, and the pinned
`oil/test_oil_DP.jl` were inspected. Table 1 uses Gurobi 11.0.2 on different
hardware; this campaign uses CPLEX 22.1.1. The source's optimizer line itself
only specifies OptimalityTol and MIPGap; the table's experimental intent is the
reference for the new PaperStyle configuration. The documented four mathematical
corrections remain exactly as in [phase4_source_corrections.md](phase4_source_corrections.md).

[`cplex.toml`](../../../environments/cplex/campaign.toml) keeps solver controls
outside the algorithms. Both source versions receive identical controls for a
given configuration, without any change in formulation between configurations.

| Gurobi Table 1 setting | CPLEX-PaperStyle setting | Meaning and limitation |
|---|---|---|
| TimeLimit=3600 | Common remaining full-procedure budget | Parent includes construction; adapter reduces native solve limit |
| Threads=1 | Threads=1 | One optimization thread |
| Presolve=0 | Preprocessing.Presolve=0 | Disables presolve |
| Heuristics=0 | HeuristicFreq=-1, RINSHeur=-1, FPHeur=-1 | Disables those heuristic mechanisms; no identical all-heuristic time fraction |
| NodeMethod=1 | MIP.Strategy.SubAlgorithm=2 | Dual simplex at nodes; parameter numbering differs |
| Cuts=1 | Listed CPLEX cut-family parameters=1 | Moderate family-level generation; no exact global Gurobi mapping; unlisted controls retain defaults |
| MIPFocus=2 | Emphasis.MIP=2 | Favors proving optimality; solver strategies differ |

CPLEX-Default leaves optimization strategy and numerical tolerances at native
defaults. Both configurations share wall-clock timing, seed zero, deterministic
parallel setting, disabled display, 512 MB work memory and 8,192 MB tree-memory
controls. These CPLEX settings do not cap the whole Julia process. In particular,
the previous Phase-4 zero-gap and 1e-9 tolerance overrides are **not** silently
applied to CPLEX-Default. CPLEX's `OPTIMAL` is its numerical status under that
configuration, not an exact rational optimality proof. All physical values and
final normalized gaps are reported explicitly.

Parameter names were checked against the installed CPLEX 22.1.1 header, without
creating an optimizer. Official references:
[MIP emphasis](https://www.ibm.com/docs/en/icos/22.1.1?topic=parameters-mip-emphasis-switch),
[MIP subproblem algorithm](https://www.ibm.com/docs/en/icos/22.1.1?topic=parameters-mip-subproblem-algorithm),
[parameter reference](https://www.ibm.com/docs/en/icos/22.1.1?topic=cplex-parameters),
and [the supplied paper](https://arxiv.org/abs/2601.08460v2).
Cross-solver matching is an approximation of experimental intent, not parameter
or timing equivalence. Native parameter acceptance/readback and the new worker's
optimization path remain unexecuted during preparation.

## Time accounting and certificates

Each planned measured execution has a **3,600-second wall budget** starting
before the existing full solve entrypoint, including layout, coefficients,
construction, attachment, solving and policy decoding. The unmodified adapter
sets CPLEX's native limit to its remaining budget, reserving its existing 0.25 s
for extraction. The parent guards the whole procedure, including construction
and the exact IR-B&B call. A complete result observed beyond the measured budget
is retained as TIME_LIMIT and does not count as a within-budget optimum.

Worker import/startup, input loading, pre-solve GC and explicit compilation
warm-up are outside the primary solve interval and recorded separately. When
the user launches a campaign, each fresh worker warms the same existing algorithm
on cheap one-state/one-report synthetic inputs with matching tuple/array arities;
IR-B&B warms the required arities 1..M. These warm-ups never use measured inputs,
share no measured algorithm state and are not pilot measurements. A separate
600-second initialization watchdog and the same memory/process caps apply.
`warmup=false` can disable them, with residual compilation still included and
recorded. `@timed` compilation/recompilation fields are retained; no run is
silently removed based on its timing. Import time is included in the parent's
initialization measurement; the worker also records warm-up and initialization
after imports.

The primary total is measured whole-solve wall time. For RDP, `tau_s` is the
existing solver-reported wall time; `tau_p = elapsed - tau_s` is the **non-solver
remainder**, including layout, preprocessing, construction, attachment,
extraction and overhead. Thus `tau_t = tau_p + tau_s` without double counting.
Coefficient-preprocessing and model-build subtimers are additional diagnostics,
not quantities to add again to tau_p. The source-total timer overlaps these
fields and is explicitly named `source_total_seconds_overlapping`. IR-B&B's
oracle and bound timers also overlap and must not be summed.

Independent `evaluate_policy` runs on the rational input after the solve snapshot
is committed. Validation time is separate, with a 300-second watchdog. Policies
are decoded by the existing adapter, never repaired using the optimum. Only
independently evaluated policies provide physical feasible objectives. A
corrected policy/objective disagreement or an invalid optimal recovered policy
is an error. The comparison tolerance is the existing
`abs(a-b) <= max(1e-7, 1e-9*max(abs(a),abs(b)))`.

IR-B&B retains its exact rational certificates. Corrected RDP retains its
numerical physical-model global upper bound after subtracting the unchanged
utility shift once. Original nominal objectives/bounds/gaps are separately
scoped to its defective source model and never used as physical optimality
references. A recovered valid Original policy can provide a physical feasible
value, but no physical global upper bound is inferred from its defective model.

For available physical LB/UB, the gap is `max(0,UB-LB)/max(1,abs(LB))`. A negative
gap beyond tolerance fails validation. If either certificate is unavailable,
the gap is unavailable. The unchanged IR-B&B has no interruption callback or
mid-search incumbent/bound export: a hard timeout cannot recover these quantities.
No algorithm is modified to create one, and no zero gap is imputed.

The scheduler records process-lifetime concurrency and concurrency over the
measured solve interval (minimum, maximum, time-weighted mean). It reconstructs
overlaps from worker launch/observed-exit and Linux monotonic solve timestamps,
including solves shorter than a sampling period. Counts include the job itself;
`competing_workers_mean` excludes it. They describe this moderately concurrent
campaign, not isolated sequential timing. Process exit detection has the polling
resolution. Other workstation activity is not controlled by this scheduler.

## Checkpoints, resume and provenance

Default output is `experiments/results/phase4_extended/`, separate from all
previous Phase-4 evidence. The scheduler holds an exclusive campaign file lock.
Workers write only to their unique attempt directory:

```text
protocol.json                    exact configuration, input manifest, source/environment hashes
environment.json                 actual CPU/RAM, platform, Python, local/source revisions
jobs/<job_id>.json                atomic final per-job record
attempts/<job_id>/0001/           retained logs, launch identity and worker checkpoints
  job.json, worker.log
  started.toml                   measured interval marker
  solved.toml                    full solve result before independent validation
  result.toml                    result after validation
  record.json                    merged metrics/status before final publication
scheduler.jsonl                  serial launch, exclusion, queue and completion events
reports/                         generated CSV, Markdown, LaTeX, PNG and PDF artifacts
```

Atomic JSON publication flushes/fsyncs the file and directory; worker TOMLs use
atomic replacement. Workers never append to a shared CSV. A per-job ID combines
instance, algorithm and configuration. Attempt numbers preserve previous errors.
The protocol fingerprints `src/`, harness scripts, both environment manifests,
solver controls, configuration and frozen inputs; a mismatch refuses resume.

SIGINT/SIGTERM cleanly terminates process groups, saves interrupted outcomes and
leaves queued jobs pending. Linux parent-death signaling terminates workers if
the scheduler is killed abruptly. Resume checks PID creation identities before
starting replacements, refusing a live orphan. It recovers already committed
worker results after a scheduler crash without repeating completed solves;
unrecoverable parent memory/concurrency metrics are left unavailable. It retries
interrupted jobs from the beginning, not from an internal B&B node checkpoint.
`status` separates pending, running, interrupted, failed and completed jobs.

## Tables, paired comparisons and figures

`summarize` reads only actual saved job files and creates:

- `table6A`, `table7A`: Original inputs, PaperStyle/Default.
- `table6B`, `table7B`: Standard informative inputs, PaperStyle/Default.
- Four compact `comparison_<dataset>_<configuration>` tables.
- `runs.csv`, `coverage.csv`, `comparison_details.csv`, `gaps.csv`,
  `agreement.csv`, `summary.json`.
- Runtime, optimality coverage, available physical gaps and observed-memory
  figures, each as PNG and standalone PDF.

Each table has CSV/Markdown/LaTeX exports. LaTeX requires `booktabs`. All captions
state **N=5 instances per problem size**. They reproduce the structure of Tables
6/7 with a smaller sample and CPLEX, not the paper's 50-instance Gurobi results.
RDP metrics are M, mean total/solver time, O/F, constraints and variables; IR-B&B
has total time, O/F, visited nodes and oracle evaluations. No LP-based RR% is
invented. MILP and IR-B&B node counts are separate units. O/F means optimal /
feasible out of five planned; Original counts concern only its nominal model.

Per-method main-table times are means over completed optimal records with an
explicit `time_n`; missing/limited/excluded cases remain visible in coverage.
Those survivor means do not establish paired performance. The compact comparison
uses **identical jointly solved, timed pairs for both means and medians**, with
`S_i = corrected_time_i / irbb_time_i`. It reports median and geometric-mean
paired speedup, timed-pair/joint counts, exclusive solved counts, separate
all-optimal medians, timeouts, exclusions, available gaps and memory. Exclusive
counts refer to current saved statuses; pending counterparts remain explicit.

Before publishing summaries, every jointly certified corrected/IR-B&B pair is
checked within the existing tolerance. `agreement.csv` also records exact
rational policy-value equality when available. A discrepancy writes the check
and stops summary generation. Undefined gaps, missing metrics and zero-length
timings never become artificial speedups. Empty reports display `--` and figures
say “No saved observations”; no performance curve is fabricated.

## Infrastructure validation and remaining limits

Safe, optimization-free validation:

```bash
python3 -m unittest discover -s problems/oil_wildcatter/test/phase4_extended -p 'test_*.py' -v
julia --startup-file=no -e 'for p in ARGS; Meta.parseall(read(p,String)); end' \
  problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl problems/oil_wildcatter/scripts/phase4_extended/worker.jl
```

All 19 infrastructure tests passed. Tests cover frozen selection/job cardinality, the absence of the old size
cutoff, scheduler caps, mixed-tier admission, OS headroom, reservation/RSS
accounting, timeout/initialization/validation limits, deliberate memory stops,
resource exclusions, interruption cleanup, atomic persistence, completed-result
recovery, live-orphan/duplicate prevention, protocol drift, locking, missing
values, paired subsets, agreement checks, LaTeX generation and PNG/PDF output.
Synthetic observations stay inside temporary test directories and never enter
the campaign output.

Preparation used Python 3.10.12, Matplotlib 3.10.8 and Julia 1.11.7 for syntax
inspection. Matplotlib emitted an unrelated unavailable-3D-projection warning;
all generated figures are 2D. No TeX engine was available, so LaTeX was generated
and checked structurally, not rendered. The CPLEX/Julia execution path remains
untested under the explicit no-experiments restriction. Model-memory estimates
are uncalibrated, RSS enforcement is sampled, and Julia compilation may remain
in measured solves. These are limitations to report when interpreting future
results, not evidence of algorithmic superiority.

Preparation starts from local commit `69840c3`. Changes comprise the three
`experiments/phase4_extended` manifest files and two TOML controls, the
`problems/oil_wildcatter/scripts/phase4_extended` CLI/selector/scheduler/worker/report/dependency files,
the isolated `problems/oil_wildcatter/test/phase4_extended` mock suite, this guide, and links/status
updates. No new commit or remote push is required to launch the prepared
infrastructure; the protocol captures actual file hashes.
