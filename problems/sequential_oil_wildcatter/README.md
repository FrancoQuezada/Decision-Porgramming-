# Sequential Extended Oil Wildcatter

Each testing decision observes the preceding report history. Skipped tests contribute an N/A report. The terminal drilling decision observes the entire history. The shared Oil physical instance and additive costs allow exact comparison of adaptive policies evaluated on the same latent distribution.

| Implementation | Scope |
| --- | --- |
| `solve_sequential_dp` | Independent exact backward dynamic program on beliefs |
| `solve_sequential_rdp`, `solve_sequential_rjt` | Dense and availability-reduced observable-segment RDP, and package junction-tree formulation |
| Table 3 pipeline | Pinned-source RDP adapter, package DP MILP, RJT and sequential IR-B&B reference runs |
| `solve_sequential_probing` | Full-information and legacy nonsequential bounds, baseline, reachability, cost-aware and combined variants |
| `:combined_cir` and `:cir` | Historical incremental CIR-I with U/L/C and consolidated CIR with U/L. The code uses these names. The cost dominance result requires ancestor-closed fixings |

To solve and cross-check a small adaptive instance from the root:

```bash
julia --project=. -e 'using DecisionProgrammingAlgorithms; x=generate_oil(2,26; states=2); @assert solve_sequential_probing(x;variant=:cir).value == solve_sequential_dp(x).value == solve_sequential_rdp(x).policy_value'
```

Original inputs come from the separate sequential source commit in the lock. The replay consumes one RNG stream per seed, including warm-up. The local cross-version check covered 450 raw arrays, yielding 400 retained input snapshots. M=8 extends the upstream loop. The local CPLEX cohorts select five indices per size. Rebuild the catalog using the two replay commands and the freeze command in the reproduction record. The published Gurobi reference CSV can be recovered locally with `python3 problems/sequential_oil_wildcatter/scripts/table3_sequential/extract_reference.py /path/to/Supplementary_material_rev3.pdf` (requires `pdftotext`). [Reproduction record](docs/table3_sequential_reproduction.md)

The informative family has five accepted instances per M=1–5. The generator records the candidate index, seed and exact positive full-information gain. `python3 scripts/prepare_workspace.py` materializes the released inputs under the names used by the historical drivers. To generate them independently run `julia --project=. problems/sequential_oil_wildcatter/scripts/sequential_informative_cplex/generate.jl experiments/results/new_informative` in a fresh workspace. Its benchmark driver accepts `prepare`, `run`, `resume` and `status` with the campaign directory. The separate combined/CIR drivers record historical references and protocol hashes.

Original results include the guarded baseline and partially executed extension. Informative results include the baseline, combined versus CIR-I comparison and consolidated CIR. The standalone eight-configuration ablation was planned. Its directory contains no terminal jobs. [Original results](results/original/README.md) · [Informative results](results/informative/README.md) · [Bounds and counterexample](docs/sequential_cir_incremental.md)
