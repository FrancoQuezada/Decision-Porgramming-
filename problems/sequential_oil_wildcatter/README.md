# Sequential Extended Oil Wildcatter

Each test decision observes earlier reports. Skip produces N/A. The final drilling policy observes the full history.

| Method | Julia entry point |
| --- | --- |
| RDP | `solve_sequential_rdp(x; optimizer=...)`, dense |
| RJT | `solve_sequential_rjt(x; optimizer=...)`, shared formulation |
| IR-B&B CIR | `solve_sequential_cir(x)`, consolidated U/L search |
| Validation | `solve_sequential_dp(x)`, independent exact belief-state DP |

`solve_sequential_cir_consolidated` is an alias. The MILP API supports HiGHS, and campaigns use CPLEX-Default. [Models](docs/sequential_oil.md) · [CIR proof and implementation](docs/sequential_cir_incremental.md)

To prepare a CIR-only run, use `python3 scripts/campaign/run.py prepare experiments/results/cir-new --methods cir` from the root. The informative catalog is part of the repository. `status` inspects the plan, and `run` explicitly starts the workers. CIR-only plans run with the root Julia environment and can execute in a fresh copy with its published inputs.

Use the RNG replay for original inputs. The generator for informative inputs is `scripts/sequential_informative_cplex/generate.jl` within this problem. It records candidate seeds and accepts instances only when the full report set has positive exact operating value of information. [Original input recovery](docs/table3_sequential_reproduction.md) · [Original results](results/original/README.md) · [Informative results](results/informative/README.md)
