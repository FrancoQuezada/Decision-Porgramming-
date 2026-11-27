# Extended Oil Wildcatter

The decision maker selects a portfolio before seeing reports, then chooses whether to drill. Passive reports can be ignored, costs are additive and nonnegative, and latent kernels stay fixed.

| Method | Julia entry point |
| --- | --- |
| RDP | `solve_rdp(x; optimizer=...)`, the source-derived Corrected formulation |
| RJT | `solve_rjt(x; optimizer=...)`, shared package formulation |
| IR-B&B | `solve_probing(x)`, exact test-portfolio search |
| Validation | `enumerate_oil(x)`, `validate_probing_bounds(x)` |

The Corrected adapter needs the pinned external source from `julia --project=. scripts/setup_external.jl`. The Julia API defaults to HiGHS. Campaigns use CPLEX-Default for both MILPs. [Correction audit](docs/phase4_source_corrections.md) · [Exact branching and bounds](docs/algoritmo_irbb.md)

Informative files are distributed with their SHA-256 catalog. To recover original inputs from the pinned generator, run `julia --project=. problems/oil_wildcatter/scripts/phase4/generate.jl` in a fresh workspace. The generator retains the repeated-seed behavior documented in the audit. [Generator audit](docs/original_generator_audit.md)

From the root, `julia --project=. problems/oil_wildcatter/scripts/examples/probing.jl 4 26` solves a small case. To prepare a future experiment, use `python3 scripts/campaign/run.py prepare experiments/results/oil-new --problem ex-ante --family informative --max-m 8`. The driver accepts an explicit `run` or `resume` and records its new protocol. Use `--methods irbb --max-m 20` to select the complete available IR-B&B catalog. [Original results](results/original/README.md) · [Informative results](results/informative/README.md)
