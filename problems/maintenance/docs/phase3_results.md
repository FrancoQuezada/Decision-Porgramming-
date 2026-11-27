# Phase 3 results: structured relaxation and reuse

Date: 2026-10-31. This phase implements an exact structured oracle, collision-safe
memoization across partial-policy B&B nodes, and conservative incremental updates.
It supports a checked class of finite influence diagrams; unrestricted general
Decision Programming and methodological novelty remain open research objectives.

## Delivered code and mathematical scope

| Component | Implementation |
|---|---|
| Structured optimization | `src/evaluation/StructuredOptimization.jl`: exact causal Bellman recurrence, observed-separator support test, enumerative fallback and relaxed-policy reconstruction |
| Context identity | `src/caching/ContextKeys.jl`: full exact model identity, relaxed information, stage, physical separator assignment and residual original fixing signature |
| Shared cache | `src/caching/SubproblemCache.jl`: native Dict, full equality despite hash collisions, optional FIFO capacity and measured counters |
| Incremental updates | `src/caching/IncrementalUpdates.jl`: immutable position keys, parent snapshots, reverse dependencies, conservative invalidation and unchanged-message reuse |
| Search | `src/algorithms/CachedIRBB.jl`: B/C/D with identical branching, feasible completions and pruning; inherited pruning separately optional |
| Non-probing instances | `problems/maintenance/code/GeneralDPInstances.jl`: decision-dependent maintenance chains, different memory/observation patterns, noisy reports, exact serialization and hashes |
| Experiments | `problems/maintenance/scripts/run_phase3.jl`, `Phase3Experiments.jl`, `run_phase3_reuse_audit.jl`; configuration `experiments/configurations/phase3.toml` |
| Independent tests | Four new `test/phase3_*.jl` files included in the existing full suite |

The original Oil algorithms, general enumerator, fixed-policy evaluators and
enumerative relaxation remain unchanged. Module inclusion and test inclusion
are additive. No dependency/Manifest update or remote write was needed.

The sufficient condition is `S_d union F_d ⊆ I_relaxed(d)` for every decision:
S is the past-variable boundary of future chance/utility factors; F contains
past variables used by any future original policy information set. This permits
forgetting irrelevant history but rejects hidden dependencies that would couple
indistinguishable histories. Unsupported cases use the old exact enumeration or
raise `UnsupportedStructuredModel`; no extra information is added silently.

Three correctness arguments are provided in the companion documents:

1. The causal recurrence produces an admissible relaxed policy and equals its
   enumerative optimum when the support condition holds. Fixed actions apply
   to every augmented history. Original chance kernels are preserved.
2. Equal immutable context keys imply identical future factors, action domains,
   boundary values and residual restrictions, hence identical exact values.
   Dictionary hash equality alone is insufficient and is never used as proof.
3. If no conservative dependency of a snapshot position changes, its residual
   problem is unchanged. Otherwise its value is invalidated, including when
   currently unreachable. This supports additions, removals and backtracking.

See `structured_relaxation.md`, `context_equivalence.md`, `hash_based_reuse.md`
and `incremental_bounds.md` for definitions, recurrence, proofs and pseudocode.
The only implemented stability rule is exact context/dependency invariance;
no additional dominance heuristic is used.

## Validation and experimental coverage

The full suite passed **6,226 checks**, including all **1,739 existing checks**.
New tests cover complete small-node bound agreement, reconstructed policies,
relevant/irrelevant fixings, decision-dependent probabilities, zero-probability
histories, noisy observations, information order, model/utility changes, forced
hash collisions, FIFO limits, cache clearing, parent/sibling/retracted updates,
parent snapshot immutability and explicit inherited-prune accounting. A negative
example has no hidden physical separator at a decision but does have a hidden
future-fixing dependency: naive independent optimization would return 1 instead
of 1/2; the support test rejects it and the enumerative fallback returns 1/2.

The experiment comprises 22 cases, 18 distinct exact original diagrams, two to
six decisions, two seeds, four original observation patterns and three relaxation
patterns. It saves **405 measured solves**, with **five warmed repetitions**
per included case/variant and rotated method order. All returned exact optima
agree with independent enumeration of original policies. B/C/D node/prune counts
agree in every repetition; complete trace equality is explicitly checked in the
small-instance tests. Work counters repeat exactly across the five measurements.

All four oracle values agree at **1,398 tested partial policies**: 1,206 exhaustive
queries across the smaller cases and 192 seeded sampled queries across eight
larger cases. Sampled queries leave at most three original rows free. These are
not exhaustive large-instance audits. Root relaxed-policy enumeration was also
checked on 17 cases. Five larger roots exceed its 8,192-policy validation guard.
Seven A timing variants exceed a separate 1,024-policy guard and are explicitly
listed in `skipped_variants.csv`; B/C/D and original-policy optima remain checked.

Twenty cases pass the structured support test; the two no-additional-information
open-loop cases deliberately exercise enumerative fallback and report no cache
reuse. The six-decision family is a restricted Markov example, not arbitrary-ID
scaling evidence. Every pruning bound uses the existing exact rational model.

## Work avoided, including reuse across distinct B&B nodes

Ordinary hits include both within-query and cross-query reuse. An additional
ablation replays the **same B&B node queries** with one cache cleared before each
query and another retained across queries. This isolates cross-node work savings
instead of attributing all hits to cross-node reuse. Counts exclude terminal zero.

| Case | B: uncached recurrences | Query-local cache recurrences | C: shared recurrences | Cross-node recurrences avoided |
|---|---:|---:|---:|---:|
| 3 decisions, seed7, remember action | 355 | 259 | 85 | 174 |
| 6 decisions, seed19, remember action | 83,395 | 13,545 | 2,107 | 11,438 |
| 3 decisions, seed7, noisy reports | 7,651 | 3,175 | 489 | 2,686 |
| Sum of the 20 supported case replays | 150,608 | 31,490 | 6,096 | 25,394 |

These totals count each case once, not five times. Across-query sharing avoids
25,394 recurrences beyond query-local memoization (80.64% of its remaining work).
Combined within/cross-query memoization reduces recurrence solves from 150,608
to 6,096 (95.95%) on this cohort. Full-policy evaluations in A are a different
unit: for the first table row A evaluates 1,448 complete relaxed policies, while
B/C/D enumerate none. No percentage is computed across those different units.

D computes the same 6,096 recurrence values as C, but reuses 486 unaffected
messages before constructing a context key. Key builds fall from 9,986 to 9,500.
In the first row they fall from 139 to 123; in the six-decision row from 3,459 to
3,395. These incremental reuses are not counted as dictionary hits. Changed
relevant restrictions are still checked by a new exact key or recomputed.

## Timing and memory observations

Each cell gives median milliseconds, with minimum–maximum over five repetitions.
Generation, exact reference optima, validation, attribution replay, garbage
collection and output occur outside the solve timing. Plan construction and
all bound/search/cache/snapshot work are included. Caches start fresh per solve.

| Case | A: enumeration | B: structured | C: shared cache | D: incremental |
|---|---:|---:|---:|---:|
| 3 decisions, seed7 | 23.052 (22.564–23.710) | 2.179 (2.056–2.563) | 2.367 (2.255–2.451) | 3.007 (2.897–3.037) |
| 6 decisions, seed19 | Not timed: guard | 325.801 (308.450–353.693) | 163.707 (159.273–169.624) | 208.011 (206.496–217.421) |
| 3 decisions with noisy reports, seed7 | Not timed: guard | 26.366 (26.162–28.530) | 26.786 (26.610–28.053) | 32.614 (32.306–34.382) |

The six-decision example has 655 B&B nodes for all B/C/D variants. C is faster
there, but cache-key construction and bookkeeping erase its work-count advantage
in some small/noisy cases. D has a higher median time than C in every measured
case, despite fewer key constructions. Dependency maintenance and snapshot
copying currently cost more than those saved lookups. Incremental correctness
is established; an additional runtime benefit is **not** established.

For that six-decision case, median Julia allocations are 290.158 MiB (B),
149.898 MiB (C) and 181.267 MiB (D). C retains 2,107 entries with a measured
cache object size of 1,127,248 bytes; D's cache is 1,126,544 bytes and its final
snapshot object is 37,768 bytes. Object graphs can share data, so those object
sizes are not disjoint memory totals. Total allocations and object sizes are not
peak RSS; active-stack snapshot peak/native runtime memory is unmeasured.

These are exploratory measurements of this generated family, with five runs and
two seeds, not a comparison with RDP or Yuan/Khaled implementations and not a
general computational superiority claim.

## Explicit answers to the research questions

**RQ1 — Bounds without complete relaxed-policy enumeration?** Confirmed for
the checked class: B/C/D use a conditional sum/max recurrence and exact rational
arithmetic, including on roots with 2,097,152 possible relaxed policies. The
enumerator remains available for independent checks and unsupported models.

**RQ2 — Which structures support the decomposition?** The sufficient condition
above includes the generated Markov maintenance chains, some limited-memory
patterns, and noisy-report models after revealing their current hidden state.
It requires observability of both physical continuation boundaries and future
fixing dependencies. It does not characterize all solvable diagrams; general
hidden-state/memory-limited optimization remains outside this structured oracle.

**RQ3 — When are different B&B continuations equivalent?** When exact model and
information identities, stage, physical separator assignment and residual fixing
signature agree. After D1=2, fixing D2(D1=1) leaves a continuation unchanged;
after D1=1 the key must change. Earlier closed utilities and enforced past actions
can drop out of the continuation, but relevant future original fixings cannot.

**RQ4 — How much work does hashing avoid?** The controlled replay attributes
25,394 avoided recurrences specifically to cross-node sharing beyond local
memoization, on the 20 supported case replays. Total recurrence work falls by
95.95% relative to the uncached recurrence. Time savings are case-dependent.

**RQ5 — Does incremental updating improve ordinary memoization?** It avoids
486 key builds in this cohort with identical values and recurrence counts.
It does not improve measured runtime here: copying/invalidation overhead makes
D slower than C. More selective data structures are a future performance
hypothesis, not an established improvement.

**RQ6 — How does relaxation affect quality/cost/reuse?** For the same open-loop
three-decision diagram at seed7, no new information gives the exact node bound
11.52 via fallback. Revealing the current state gives 21.08 (slack 9.56), with
32 relaxed policies. Revealing all past chance states gives the same 21.08 but
128 relaxed policies. The structured continuation discards that irrelevant extra
history, whereas reference enumeration grows. This example demonstrates the
tradeoff, not a universal rule selecting the best information set.

**RQ7 — What is methodologically new?** No novelty claim is established. Context
hashing, AND/OR merging, information bounds and incremental inference have clear
antecedents in Yuan/Khaled/Ma. The explicit handling of original partial-policy
fixings and its conservative equivalence/invalidation contracts provide a sound
research implementation, not evidence of a new method beyond the literature.
Potential contributions require stronger bounds/decompositions, broader models,
and comparisons against those established algorithms.

## Reproduce and inspect

```sh
julia --project=. -e 'using Pkg; Pkg.test(;allow_reresolve=false)'
julia --project=. problems/maintenance/scripts/run_phase3.jl
julia --project=. problems/maintenance/scripts/run_phase3_reuse_audit.jl
```

Exact input files are in `experiments/instances/phase3/`. Output files under
`experiments/results/phase3/` are `benchmarks.csv`, `root_bounds.csv`,
`bound_validation.csv`, `skipped_variants.csv`, `reuse_attribution.csv`, both
environment records and `test_log.txt`. Julia 1.11.7 and the unchanged Manifest
were used. Hardware, source/config/Manifest hashes and actual Git revisions are
recorded. No external solver is used by the new bounds.

Validated milestone commits: `0255d5e` decomposition/proof contract; `664425a`
structured oracle; `175fc4a` exact cache; `d2f3240` incremental updates;
`15ab1b3` expanded tests/experiments; `3056c53` cross-node attribution. The final
evidence/documentation commit is in `git log`. All changes are local.

Remaining limitations include the conservative support test, possible exponential
separator/fixing-signature size, materialization of original policy rows, exact
arithmetic cost, incremental snapshot overhead, and guarded/sampled validation of
larger relaxed-policy spaces. General policy constraints, risk objectives,
belief-state optimization, minimum SIS selection and junction-tree implementations
are not supplied by this phase. A competitive unrestricted general DP solver
remains an objective rather than a validated deliverable.
