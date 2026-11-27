# Phase 4 — CPLEX RDP versus exact probing IR-B&B

Completed 31 October 2026. **The corrected, source-derived RDP and unchanged
probing IR-B&B agree in all 374 jointly certified cases**: 249 original-generator
and 125 informative instances. All 374 recovered RDP policies attain the same
exact rational utility as IR-B&B. The largest floating objective discrepancy
across all 824 reference comparisons is 2.146e-12.

This is evidence for the ex-ante expected-utility Oil Wildcatter specialization,
not a validation of a general exact DP algorithm or a methodological novelty claim.

## Environment and source validation

Native CPLEX 22.1.1 / CPLEX.jl 1.1.1 passed a two-variable MILP and a
1,100-variable integer license check before experiments. The isolated environment
locks Julia 1.11.7, JuMP 1.32.1 and MOI 1.54.0; root Project/Manifest are unchanged.
See [setup, license check and parameters](../../../docs/cplex_environment.md).

The experimental source remains clean at commit
`47d4a32716e9642fb1a04d67cce48204446d597b`. Solver adaptation and safe extraction
are AST-checked independently of four mathematical corrections: report axis,
coefficient tensor shape, fixed-coordinate ranges and drilling compatibility
axis order. The [source audit](phase4_source_corrections.md) gives every change,
the equivalence argument and comparison with the actual paper. Corrected dense
model counts match Table 6's RDP counts for M=1..4. Utility coefficients, shift,
big-M multipliers, continuous observation variables and structural-zero columns
are retained. The independent structural-zero RDP is an additional reference,
not the principal comparator.

The full root suite passed **6,315 checks**, preserving all 6,226 previous checks
and adding 89 source-adapter and ablation checks. Neither Oil IR-B&B nor the
previous general/structured/cached/incremental implementations was modified.
The external references remain unmodified; no remote repository was created or pushed.

## Inputs and common objective

Campaign A uses all 50 supplied seeds for each M=1..8: **400 snapshots**. Generator
expressions are extracted unchanged from the pinned source. Raw Float64 bits and
seed mappings are archived. All 400 have identical geological rows, identical
test-report rows and identical test costs. Their tests are uninformative about
the oil state, unlike the paper's described state-dependent distribution.
IR-B&B selects no tests and prunes at the root on all 400.

Campaign B has **210 statistically informative snapshots**: 5 seeds × 5 profiles
× M=1..8, plus 10 two-state cases at M=9/10. The existing independent generator
varies geological/report state counts, accuracy, costs, drilling costs and
rewards. Profiles are `standard`, `expensive`, `accurate`, `two_state` and
`four_state`; exact options are in `problems/oil_wildcatter/scripts/phase4/generate.jl`.
Among 205 solved informative cases, 144 select tests. All 40 `expensive` cases
select none, as do 21 of 35 solved `four_state` cases. Statistical informativeness
therefore does not imply positive economic value of testing.

All methods reload the same frozen canonical rational snapshot. MILPs use its
Float64 image; original raw inputs are retained separately. Exact row normalization
changes the Float64 image by at most 2.22e-16. A literal-input diagnostic checks
nine small original cases for both source versions: 18 raw/canonical pairs,
maximum objective difference 1.137e-13.

All physical values subtract the unchanged utility shift once. Corrected-model
comparison tolerance is `abs(a-b) <= max(1e-7, 1e-9*max(abs(a),abs(b)))`.
Original-source objective/bounds after shift subtraction are **nominal defective
model values**, not physical certificates. Exact rational pruning never uses
CPLEX bounds. Reported normalized gaps use `(UB-LB)/max(1,abs(LB))`, after shift
removal, with unavailable metrics left empty.

## Execution protocol and limits

A pilot contains 120 measured runs at M=1..8 plus separately retained warm-ups.
It guided resource guards; pilot timing overlapped development checks and is
excluded from primary timing. The main campaign contains **2,112 records**.
There are **292 additional repetitions** on small cases (M=1..4, three seeds,
original/standard/accurate profiles). Every one of the 146 repeated case/method
combinations has three raw measurements; 142 have three without residual JIT.

Optimization jobs run sequentially on an Intel Core i7-1260P (16 logical CPUs,
approximately 31 GiB RAM), with Julia, BLAS and CPLEX thread settings one. Original
and corrected models share all CPLEX parameters: relative gap zero, absolute gap
1e-9, integrality/primal feasibility tolerances 1e-9, random seed zero, wall-clock
time and output disabled. Explicit parameters are saved in the verification
artifact and shared configuration module.

The common total wall budget is **10 seconds**, with **2 GiB sampled RSS**.
Source models above **100,000 variables** or **2,000,000 estimated matrix
summands** are excluded before construction. These exclusions are not observed
out-of-memory events or measured solver failures. CPLEX receives the remaining
budget after construction, with 0.25 seconds reserved for extraction. Work/tree
memory settings are 512/1,024 MB. All six main-campaign stops were killed by the wall
watchdog; there were no RSS-limit events, native time-limit returns or execution
errors. A killed process supplies no recoverable incumbent/checkpoint, so its
objective, bounds, gap and unfinished counters remain unavailable.

Each algorithm has a separate worker lifetime. Startup and matching-input
warm-ups precede measurement; cheap inputs also compile tuple/array arities after
restarts. Ten main measurements still contain residual Julia compilation
(`compilation_time + recompilation_time > 1e-6` seconds),
including one following a killed worker; they remain in the raw data and
correctness counts but are excluded from steady-state timing/memory summaries.
Their IDs and JIT times are recorded. Repeated timings use the same exclusion.

Execution time includes coefficient preparation, model construction, optimizer
attachment, optimization and policy recovery. Loading, pre-run GC, startup,
warm-ups, serialization and independent exact policy validation are excluded;
validation time is saved separately. The outer watchdog covers validation too.

The workstation was **not exclusive**. An unrelated Julia campaign with 14
threads was observed during late reference/repeated runs; see
`experiments/results/phase4/host_activity.txt`. CPU frequency/affinity were not
controlled. Repeat variability includes host contention and phase-to-phase load
changes. The timing results are descriptive observations, not statistical evidence
of general superiority or a reproduction of published Gurobi times.

## Coverage and optimality

| Campaign | Method | Planned | Optimal status | Size guard | Wall limit |
|---|---|---:|---:|---:|---:|
| A | Original RDP / CPLEX (nominal model) | 400 | 300 | 100 | 0 |
| A | Corrected RDP / CPLEX | 400 | 249 | 150 | 1 |
| A | IR-B&B (exact) | 400 | 400 | 0 | 0 |
| A | Independent RDP / CPLEX | 150 | 150 | 0 | 0 |
| A | Exact enumeration | 150 | 150 | 0 | 0 |
| B | Original RDP / CPLEX (nominal model) | 42 | 29 | 13 | 0 |
| B | Corrected RDP / CPLEX | 210 | 125 | 85 | 0 |
| B | IR-B&B (exact) | 210 | 205 | 0 | 5 |
| B | Independent RDP / CPLEX | 75 | 75 | 0 | 0 |
| B | Exact enumeration | 75 | 75 | 0 | 0 |

For Original RDP, “optimal” refers only to its defective nominal model. For the
corrected/independent RDP it is CPLEX's numerical optimality status; IR-B&B and
enumeration certify the canonical rational problem exactly.

The principal comparison has **374/375 attempted corrected models optimal**;
235 additional corrected cases hit the preflight guard. IR-B&B solves
**605/610 attempted instances exactly**. The one corrected-model wall stop is
`A_m5_i12`. The five IR-B&B stops are every `four_state`, M=8 seed. Corrected
standard three-report models stop at M=5 under the size guard; two-state models
reach M=6 and four-state models M=4. IR-B&B reaches M=8 in three-report profiles,
M=7 in four-state cases, and M=10 in the two-state extension.

There are **824 successful comparisons** with IR-B&B: 374 corrected RDP,
225 independent RDP and 225 enumeration runs. Every floating objective agrees
within tolerance, and **all 824 independently evaluated policy values agree
exactly as rationals**. Reloading and independently reevaluating all **1,429
saved valid main-campaign policies** also passes. Different optimal policies are
allowed; policy identity was not required.

Original RDP agrees nominally on all 300 executed original-generator cases,
but it returns **zero complete reachable policies in 329 solved models**.
On informative diagnostics it agrees nominally in only 10/29 cases and disagrees
in 19/29. For `B_standard_m1_s7`, Original reports 40.7839224 versus the physical
optimum 43.2376375. Missing/non-one-hot reachable chart rows are reported rather
than repaired from the objective. This audits the pinned implementation and does
not invalidate the paper's mathematical RDP results or establish which historical
code revision produced its tables.

Optimal-status coverage (`local_archive/diagnostics/figures/phase4/coverage.png`)

The denominator includes guards. Campaign B's Original curve is a one-seed
per-profile diagnostic subset; the two principal methods use all five seeds.

## Runtime, variability and memory

Campaign A medians and interquartile ranges across completed, compiled runs:

| M | Corrected median [Q1, Q3], s | IRBB median [Q1, Q3], s | Corrected timing n / 50 |
|---:|---|---|---:|
| 1 | 0.00395425 [0.00366737, 0.00454839] | 7.7202e-05 [7.50837e-05, 7.9098e-05] | 50 |
| 2 | 0.0112868 [0.0104715, 0.0126518] | 0.000144153 [0.000134863, 0.000196092] | 50 |
| 3 | 0.0269544 [0.0250238, 0.0296775] | 0.000704471 [0.000651279, 0.000767352] | 50 |
| 4 | 0.211402 [0.202004, 0.221692] | 0.0024269 [0.00230592, 0.00252218] | 50 |
| 5 | 2.2388 [2.11628, 3.25828] | 0.00691734 [0.00448706, 0.00721001] | 48 |
| 6 | — | 0.0124165 [0.0116529, 0.0140487] | 0 |
| 7 | — | 0.0397386 [0.037598, 0.0403843] | 0 |
| 8 | — | 0.132453 [0.0892513, 0.135368] | 0 |

The M=5 corrected row excludes one wall stop and one residual-JIT timing.
These within-size IQRs vary over seeds; they are distinct from the three-run
within-case variability in `repeated_timings.csv`. Those repeated medians,
quartiles, minima and maxima are provided for 142 complete steady-state triples.

Completed runtime medians (`local_archive/diagnostics/figures/phase4/runtime.png`)

These curves contain completed runs only; Campaign B mixes state/report regimes
and survivor sets. The fixed-profile curves below are the appropriate view for
interpreting size growth. Missing points denote guards or timeouts, not zero time.

Informative profile runtimes (`local_archive/diagnostics/figures/phase4/profile_runtime.png`)

For example, at M=5 the standard profile has median corrected time 2.839 s and
IR-B&B time 0.02015 s. At M=6 the two-state medians are 5.165 s and 0.007653 s.
These observations include different numeric arithmetic and implementation costs;
they do not isolate a formulation-only or general algorithmic speed advantage.

| Method, Campaign A | M | Median total RSS, MiB | Median Julia allocation, MiB |
|---|---:|---:|---:|
| Original RDP / CPLEX (nominal model) | 6 | 913.2 | 2327.2 |
| Corrected RDP / CPLEX | 5 | 812.1 | 983.7 |
| IR-B&B (exact) | 5 | 667.1 | 2.1 |
| IR-B&B (exact) | 8 | 788.1 | 79.9 |

Julia allocation is cumulative allocation traffic, not retained memory: the
Original M=6 model allocates more than its sampled resident peak. Resident totals
include Julia, loaded libraries, compilation and previous same-algorithm
allocations. Samples are every 20 ms, can miss short peaks, and are not isolated
OS per-run high-water marks. Baseline RSS and sampled increases are also saved.
No minimum-memory or universal memory superiority claim follows from these totals.

Sampled process memory (`local_archive/diagnostics/figures/phase4/memory.png`)

For Original at M=6, median coefficient preparation is 1.048 s, construction
1.542 s and CPLEX solve 0.0523 s. For Corrected at M=5 these are 0.590 s,
0.694 s and 0.838 s. Corrected dense variables grow as
`2*(2R)^M + 2*R^M + 2M`, with `R = reports+1`: 67,594 at M=5 and
532,492 at M=6 for three reports. The guard excludes the latter before allocating.
Preprocessing, construction and the numerical solve all matter; the original's
faster defective model is not a valid physical optimization baseline.

## Search and oracle bottlenecks

| Profile and M | Median visited nodes | Portfolio-oracle misses | Cache hits | Median oracle-time / elapsed |
|---|---:|---:|---:|---:|
| Original, M=8 | 1 | 2 | 2 | 99.97% |
| Standard, M=7 | 87 | 100 | 317 | 99.59% |
| Four-state, M=7 | 29 | 53 | 111 | 99.96% |
| Two-state, M=10 | 223 | 398 | 948 | 99.25% |

The exact report-assignment oracle dominates larger completed runs. A full
portfolio already has `reports^M` histories: 6,561 with three reports and 65,536
with four at M=8. Cache reuse saves repeated portfolio evaluations, but cannot
remove the initial full-portfolio computation. The four-state M=7 profile has
fewer median search nodes than standard M=7 yet takes longer (3.444 s versus
0.548 s). This distinguishes per-oracle cost from search-tree size.

IRBB search and cache statistics (`local_archive/diagnostics/figures/phase4/search.png`)

`evaluation_time` and `bound_time` overlap: the latter includes oracle work inside
upper-bound calls, so they must not be added. Oracle misses are distinct portfolio
computations, not counts of hidden-state assignments. CPLEX nodes and IRBB nodes
also have different meanings. No new branching, dominance, relaxation, caching
or oracle improvement was introduced in this phase.

## Research questions

| Question | Evidence-based answer |
|---|---|
| RQ1: Same optimum? | Yes in all 374 jointly certified principal cases; recovered physical policy utilities match exactly. |
| RQ2: Both datasets? | Yes: 249 original-generator and 125 informative pairs. Large guarded/stopped cases remain uncertified by both methods. |
| RQ3: Original versus corrected? | 19/29 informative nominal disagreements; 0/329 complete original policies. Corrected policies and Table-6 counts validate the repairs. |
| RQ4: Runtime growth? | Dense model construction/coefficient counts and exact report enumeration grow rapidly; fixed-profile plots and raw IQRs quantify the observed range. |
| RQ5: More solved within this protocol? | IR-B&B 605/610; corrected RDP 374/610, with 235 guards and one wall stop. Guards must not be called measured solver failures. |
| RQ6: IRBB bottleneck? | Exact information evaluation dominates larger completed cases; all five four-state M=8 cases exceed 10 s. |
| RQ7: Caching/search evolution? | Node/miss/hit counts grow on informative inputs; caching is substantial, while first-time exact oracle costs still dominate. |
| RQ8: Attribution? | Original-data triviality, verified source repairs, dense-column retention, numeric precision, CPLEX settings and host load all matter; solver-only adaptation preserves mathematical ASTs. |

## Artifacts, commits and remaining scope

Reproduce using `local_archive/experiments/phase4/README.md`.
`experiments/results/phase4/runs.csv`, `agreement.csv`,
`original_discrepancies.csv`, `repeated_timings.csv`,
`saved_policy_validation.csv` and `summary.json` contain machine-readable results.
The 610 canonical inputs plus 400 raw upstream snapshots are in
`experiments/phase4/inputs.tar.gz`. The 2,692 per-run TOMLs, including policies,
parameters, hashes, warm-ups and statuses, are in `raw_runs.tar.gz`;
`archive_manifest.json` records checksums. Figures also have standalone PDF exports.

Verified local milestones: `2e12d89` (CPLEX environment/license), `d68a401`
(source adapters, repairs, tests and snapshots), `1de197d` (restart warm-up
safeguard), `15a0447` (timing exclusions and separate profile plots). Every completed
run records its code hash, environment hash and available source revision.

Remaining limitations are the 10-second budget, conservative dense-model guards,
five larger informative IRBB timeouts, one corrected-model timeout, partial
large-case overlap, residual-JIT exclusions and nonexclusive hardware. Longer
isolated campaigns and broader diagram classes have not been validated here.
No general exact DP algorithm, scientific novelty or unrestricted computational
superiority is claimed.
