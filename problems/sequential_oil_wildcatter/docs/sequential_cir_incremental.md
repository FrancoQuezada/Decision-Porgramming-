# Consolidated sequential CIR

The active search is the U/L implementation used on 12 November 2026. `solve_sequential_cir` returns the exact rational incumbent and bound. `solve_sequential_cir_consolidated` names the same function.

## Recurrence and certificate

Assume passive reports, unchanged causal kernels, conditional independence given geology, full recall of reports, nonnegative additive costs and one unconstrained binary drilling decision. For joint mass `q_h(o,s) = p(o) p(s|o) prod(p_j(h_j|s))` over available reports, write `f=c_i sum(q_h)`. N/A contributes likelihood one. At a terminal history both messages equal `max(0, sum(q_h(o,s) payoff(o)))`.

Let `S_V` be the skip child message and `T_V` the sum of test children for `V ∈ {U,L}`.

| Row status | U | L |
| --- | --- | --- |
| Fixed skip | `S_U` | `S_L` |
| Fixed test | `T_U-f` | `T_L-f` |
| Free | `max(S_U,T_U)` | `S_L` |

U preserves the original admissible actions, fixings, information and causal probabilities. A test at a free row is charged zero in the relaxation, so every physical completion has a relaxed counterpart of at least its physical value. The two alternatives at free rows matter because a test may reach a costly mandatory descendant. Fixing a row can only decrease U, and all ancestor operators are monotone. Canonicalization removes only unreachable fixings. At complete reachable policies U is the physical objective. L is the value of setting all free rows to skip and choosing the best terminal drilling rule. Improving L is checked using an independently traversed physical policy.

The root certificate compares the all-skip policy with `F(N)-minimum(costs)`, or closes the zero-test problem immediately. More passive observations cannot reduce the operating reward when the original policy can ignore them and the underlying kernels and actions remain feasible. Every nontrivial policy pays at least the cheapest cost because the first purchased test is reached with probability one along the deterministic N/A prefix. The DFS uses the first reachable unfixed row and visits skip before test. The upper bound and incumbent are compared exactly. A cooperative timeout returns the incumbent with the valid root bound.

## Incremental updates

Each history has a unique parent. Simultaneous fixings or removals affect only the union of their ancestor paths. Those positions are recomputed from deepest to shallowest. A rollback restores both the saved messages and signatures. The solve-local cache interns exact continuation descriptions including the row, fixing and relevant child signatures. Free rows retain both continuations in the key. Dictionary equality compares full key content after hash lookup. The cache is isolated by instance and bounded by its existing capacity.

`:reference` recomputes U/L independently using joint `(O,S)` masses. `:incremental` exercises path updates without memoization and `:cached` is the campaign mode. These modes test the same search. Exhaustive tiny models verify feasibility, monotonicity, zero-probability branches and bound validity. The separate belief-state DP supplies the physical optimum. [Validation and results](../../../docs/STATUS.md)
