# Audit of the preserved Oil sources

Audited commit: `47d4a32716e9642fb1a04d67cce48204446d597b`.
Julia: 1.11.7. All observations below concern this exact source version.
The 2026 mathematical RDP formulation is distinct from these implementation
discrepancies; the audit does not invalidate the paper's mathematical propositions.
The source checkout is unmodified and is not redistributed by this project.

## Reproducible extraction and generator checks

Run `julia --project=. problems/oil_wildcatter/scripts/audit_original_generator.jl`.
`OriginalSources.original_data` parses the original file, selects the actual
generator statements inside its iteration, and evaluates them with only the
required local `No_tests`, `seed`, and `No_states=3` inputs. It does not replace
their random-number expressions with an independently reconstructed generator.

The suspect behavior is confirmed in Julia, not inferred only from text:

- `test_oil_DP.jl`, lines 128–131: every geology row is drawn with a newly
  constructed `Xoshiro(seed+1)`. All rows of P(S|O) are bit-identical.
- Lines 136–140: every selected-test report row, across both test and geological
  state, uses a new `Xoshiro(seed+2)`. All these conditional distributions are
  bit-identical. N/A probability is zero if tested and one if skipped.
- Lines 142–145: all tests get the same positive cost because each draw recreates
  `Xoshiro(seed+3)`.
- The same RNG patterns occur in the DP_old and RJT source generators.

The CSV `experiments/results/original_generator_audit.csv` records 15 instances:
the first three supplied seeds at each M=1,...,5. It tests exact equality of the
source Float64 arrays, then converts/normalizes the probability rows to the
documented rational input semantics. It enumerates every portfolio in each
instance and verifies exact equality `F(T)=F(∅)`. All 15 have optimal empty
portfolios with their positive test costs. The code pattern explains the
equality for every seed under the same Julia RNG behavior; the empirical dataset
remains explicitly limited to those 15 rows.

Since S is independent of O and selected reports are independent of S, the reports
provide no information about O. Even fixing only one of these two independences
would leave the other sufficient to remove the value of information in this DAG.
Changing all RNG calls would define a new dataset, not reproduce the original.

## Comparison to the supplied v2 paper

Section 4.3, Figure 2 and Table 5 specify 4 report states (N/A plus 3 geological
labels), state-dependent conditional distributions whose most likely state
matches the conditioning O/S state, and randomly selected test costs. Identical
rows cannot have the stated matching most-likely state for all three conditioning
states. The source does not implement that sharpness/matching construction.
The paper describes two independent reward draws for medium/wet and zero for
dry; the code sorts **three** draws and overwrites the smallest with zero,
retaining the upper two order statistics. These are different constructions.

## Formulation and objective discrepancies

Classification by inspected equations:

| File | Actual formulation |
|---|---|
| `oil/test_oil_DP.jl` | RDP-style observable `y`, hidden O/S preprocessing, policy z and (8d)-style groups |
| `oil/test_oil_DP_old.jl` | Package path compatibility DP |
| `oil/test_oil_RJT.jl` | Package rooted junction tree model |

The original RDP function additionally has two source issues:

1. `ST=1:No_states` at line 12, used for reports at lines 16,18,26–28.
   With `No_states=3`, its report state space is 1:3, but source array T has
   4 report columns, with N/A first. The final non-N/A report state is omitted.
2. At lines 44–64, fixed state values are passed to `length` and then used as
   dimensions for `CartesianIndices`. In Julia `length(2)==length(3)==1`;
   consequently a fixed state k produces index 1 instead of index k. For example,
   the test-action groups for k=1 and k=2 use the same left-hand variable set.
   One-hot drilling constraints for different report histories likewise repeat
   the first history rather than fixing each requested history.

Run `julia --project=. problems/oil_wildcatter/scripts/audit_original_formulation.jl`. This executes the
original function body, with only the solver assignment and solve-call monitoring
adapted in its AST. No variables, coefficients, constraints or state ranges are
fixed. On all nine independent informative inputs (M=1,2,3; seeds 11,25,26), its
nominal shifted-back objective differs from independent enumeration. For M=1,
seed 26, the original function returns 0 while the verified optimum is
9.95347068325642. These results are in `original_formulation_audit.csv`.
They jointly demonstrate the implementation discrepancy; no ablation attributing
a particular amount of error to either source issue has been performed.

In DP_old and RJT, `Y_T[:] = [0,V[2,i]]` assigns **zero** to both test actions,
although `V[1,i]` was generated as a negative testing cost. Their terminal utility
uses reward for drill and drilling-cost for no-drill, equal to the desired
terminal net utility plus the constant c_D. This is an objective offset plus a
different test-cost model. On the original uninformative instances, free tests
cannot help, masking the cost discrepancy in the optimum.

The package's DP `expected_value` includes `diagram.translation`. The RJT
`expected_value` sums original local utilities and does not include that path
translation. The adapter explicitly removes c_D and the translation where
applicable; subtracting the same shift from both formulations would be wrong.

The pinned package also declares `Utility = Float32` (`influence_diagram.jl`,
line 342) and sums path utilities and translations in that precision. Thus
passing noninteger synthetic costs through its public utility API changes the
numeric objective, even with tighter solver tolerances. For M=1/seed26, package
DP reports 9.953474626882453 whereas exact reevaluation of its recovered policy
on the common input is 9.95347068325642. The adapter computes the maximum
full-path utility perturbation over all portfolios/O/actions (3.943626e-6 here)
and retains the raw model objective separately from physical policy value.
Tests require exact equality of the recovered policy value to the independent
optimum and bound the raw objective difference by the measured utility
perturbation plus the original numerical tolerance. The primary three-way
enumeration/IRBB/independent-RDP comparison retains its `1e-7`/`1e-9` tolerances.

## Baseline execution and scientific consequence

`scripts/reproduce_paper.jl` loads the original RDP function at runtime, maps
Gurobi's solver settings to HiGHS, and runs M=1,2,3 on each first supplied seed.
It also reconstructs the original DP/RJT input assignments using the pinned
package, and executes that package on properly charged common inputs separately.
The 18 CSV rows retain model size, construction/preprocessing/solve/total times,
status and utility shifts. Nominal shifted-back original-model values are not
asserted to be valid physical objectives on general inputs. The same script
checks independent RDP and common-input DP/RJT against the exact target.

All six variants happen to agree on these three **uninformative** inputs after
offset accounting; this does not validate the original RDP implementation.
The informative audit is essential evidence that the agreement masks defects.
No attempt was made to regenerate all published timing tables, to change upstream
results, or to infer the correctness of unseen source versions.

Gurobi.jl 1.7.6 is installed in the user's global environment, but creating its
environment returns error 10009 (no license). HiGHS is the reproducible open
baseline. The original experiment repository contains no Project/Manifest or
license file at the pinned commit. Its entire 50-instance campaign is not run by
the smoke adapter, which avoids original scripts' writes into `Results/`.

Source links: [RDP script](https://github.com/toubinaattori/Decision-Programming-new-formulation/blob/47d4a32716e9642fb1a04d67cce48204446d597b/oil/test_oil_DP.jl),
[DP script](https://github.com/toubinaattori/Decision-Programming-new-formulation/blob/47d4a32716e9642fb1a04d67cce48204446d597b/oil/test_oil_DP_old.jl),
[RJT script](https://github.com/toubinaattori/Decision-Programming-new-formulation/blob/47d4a32716e9642fb1a04d67cce48204446d597b/oil/test_oil_RJT.jl),
[paper v2](https://arxiv.org/abs/2601.08460v2).
