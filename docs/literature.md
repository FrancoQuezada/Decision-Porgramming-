# Sources, prior art and open research

The primary source priority is mathematical papers, then the corresponding
inspected implementation, then the research handoff, then prototype claims.
The full handoff was read before coding. These notes concern the specific
definitions and algorithmic sections inspected; they do not assert reproduction
of every experiment or every result in each paper.

| Source | Material inspected | Relation to this repository |
|---|---|---|
| Salo, Andelmin & Oliveira (2022), EJOR 299, 550–565 | Sections 3.1–3.5: policy compatibility, assignment paths, probability/utility MILP | Formal model and policy evaluation semantics |
| Terho, Oliveira, Salo & Munari (2026), arXiv:2601.08460v2 | Section 2, (3), Section 3.1, (6), (8), risk/size discussion, Section 4.3/Figure 2/Table 5 | Independent expected-utility RDP specialization; original-code audit |
| Ma et al. (2024), arXiv:2407.10669v1 | Section 3, Lemmas 1–2; sampling-bound distinctions in Section 4 | Established portfolio monotonicity and single-element IR-B&B bound |
| Yuan, Wu & Hansen (2010), UAI 690–699 | Section 3, Theorems 1–2; Section 4 incremental inference | Existing influence-diagram B&B with information-augmented bounds and SIS |
| Khaled, Yuan & Hansen (2013), UAI 471–480 | Relaxed-ID bounds, context merging, incremental join-tree search, correctness theorem | Existing exact limited-memory AND/OR graph search |

The supplied 2022 and 2026 PDFs are in `papers/`. The supplied 2026 PDF's hash
matches the latest arXiv v2 (22 October 2026), checked on 30 October 2026. Ma,
Yuan and Khaled were downloaded from primary arXiv/conference sources into the
ignored `external/papers/` for local research. Hashes and locations are recorded
in `docs/sources.toml`.

Ma's upper bound `F(N\B)-cost(A)` already exists under the appropriate cost
monotonicity assumptions. The Oil specialization adapts its exact finite-support
oracle to a latent-geology factorization. Its Julia implementation is an
engineering contribution to this repository; methodological novelty is not
claimed. The implementation uses deterministic exact bounds, not confidence
interval estimates for pruning.

Yuan et al. explicitly augment decision information using nondescendant random
variables to construct upper-bound diagrams. They use sufficient information
sets to simplify inference and incremental join-tree messages during B&B.
Khaled et al. extend search to limited-memory diagrams using AND/OR decision
graphs and contexts, with relaxed information bounds and shared subproblems.
Thus information relaxation inside B&B for influence diagrams is established
prior art. This repository's elementary enumerative partial-policy prototype
does not implement their graph search, SIS selection or inference machinery.

Terho et al.'s RDP reduces variables by aggregating hidden states. Observable
segment enumeration and expected-coefficient preprocessing can still grow
exponentially. The local independent Oil model applies only to expected utility
and the ex-ante structure. CVaR/water and turbine campaigns have not been
reproduced; no conclusion about their performance follows from this work.

The user's own probing-enhanced lot-sizing/AIR-B&B manuscript, proofs and
implementation were **not provided**. No theorem, dominance/stability mechanism,
or performance result from that work is assumed.

Potential research directions are efficient valid relaxed-policy oracles,
choice of information sets balancing bound slack and oracle cost, incremental
inference/cache reuse, and broader diagram classes with explicit preserved policy
constraints. These require proofs and comparison against the cited methods.
Logic-based Benders and branch-and-price remain proposals; neither an exact
evaluator alone nor a shortest-graph-path analogy establishes useful valid cuts
or a tractable pricing problem. No new general exact competitive algorithm has
been established here.

Primary links: [Salo et al.](https://doi.org/10.1016/j.ejor.2021.12.013),
[Terho et al. v2](https://arxiv.org/abs/2601.08460v2),
[Ma et al. v1](https://arxiv.org/abs/2407.10669v1),
[Yuan et al.](https://proceedings.mlr.press/r8/yuan10a.html),
[Khaled et al.](https://proceedings.mlr.press/r11/khaled13a.html).

## Phase 3 comparison (2026-10-31)

The same primary PDFs were revisited, especially Yuan Section 4's incremental
message propagation and Khaled Section 3.1's context hash table, context definition,
and coalescence discussion. Primary source metadata was checked again; the
available Terho paper remains v2. The local PDF hashes remain in `sources.toml`.

| Mechanism | Established antecedent | Phase-3 implementation and distinction |
|---|---|---|
| Information-relaxed upper bounds | Yuan Theorems 1–2, Khaled relaxed IDs, Ma Lemmas 1–2 | Uses the previously validated embedding and fixed original chance kernels |
| Separator/observability criterion | Sufficient/requisite information and exact dynamic programming | Conservative static factor scopes plus original fixing dependencies; no minimum SIS construction |
| Conditional sum/max recursion | Classical influence-diagram evaluation / dynamic programming | Exact Bellman optimization only after an explicit information support check |
| Context merging and hashing | Khaled Section 3.1 explicitly hashes contexts and merges equivalent OR nodes | Canonical residual partial-policy fixings are included in continuation keys; this is not claimed novel |
| Incremental message reuse | Yuan Section 4 and Khaled incremental join-tree evaluation | Dependency-directed continuation snapshots, not junction-tree clique potentials |
| Path and policy semantics | Salo Sections 3.1–3.5 and Terho expected-utility models | State assignments and deterministic mappings; no shortest-path interpretation |

Observed reductions in recurrence solves establish an improvement over this
repository's uncached recurrence on the measured family. They do not establish
an improvement over Yuan/Khaled's algorithms: those algorithms were not executed
or benchmarked here. No methodological novelty is established for hashing,
separator states, information relaxation or incremental invalidation. The explicit
fixing signatures and sufficient support condition are useful implementation
contracts; a contribution claim would require a more complete prior-art comparison
and demonstrably new theory or broader computational evidence.
