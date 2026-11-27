# Extended Oil Wildcatter

The decision maker purchases a subset of passive geological tests before seeing any reports. After receiving the selected signals, the drilling policy maximizes expected net profit. The latent oil and geology distributions stay fixed. Reports can be ignored and testing costs are additive and nonnegative. These assumptions allow the information-relaxed operating value to upper-bound a portfolio completion.

| Implementation | Role |
| --- | --- |
| `solve_probing`, `enumerate_oil` | Rational IR-B&B over required/forbidden portfolios and independent exhaustive evaluation |
| `solve_rdp` | Structurally specialized JuMP RDP with independent physical policy evaluation |
| `solve_paper_rdp` | Runtime adapters for the original and corrected source models. The original model can report an optimum for a defective nominal objective |
| `solve_rjt`, `scripts/OriginalSources.jl` | Shared junction-tree formulation and package DP/RJT baselines |

The pinned ex-ante generator repeatedly initializes its random streams inside loops. Its identical conditional rows can make tests uninformative. Preserve this behavior when recovering original instances. The independent informative main profile uses `generate_oil(M, seed; accuracy=.8)`. The catalogs give the exact archived selection, hashes and historical paths. Only informative TOMLs and the small validation fixtures are distributed. [Generator audit](docs/original_generator_audit.md) · [RDP corrections](docs/phase4_source_corrections.md)

## Execution and evidence

From the repository root, `julia --project=. problems/oil_wildcatter/scripts/examples/probing.jl 4 26` solves a small case. Use `scripts/examples/rdp.jl` in this problem for its independent MILP. Run the Julia suite from the root for bound validity, degenerate inputs and equality with exact enumeration.

For a fresh campaign workspace run `python3 scripts/prepare_workspace.py` from the repository root. To rebuild the external ex-ante inputs, obtain the pinned sources, then run the following in order from the root. Use a fresh workspace for generation, since the historical generator writes fixed names.

```bash
julia --project=. problems/oil_wildcatter/scripts/phase4/generate.jl
python3 problems/oil_wildcatter/scripts/phase4/archive.py
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl prepare
julia --project=. problems/oil_wildcatter/scripts/phase4_extended/benchmark.jl plan
```

The same driver accepts `run` for an explicitly requested campaign with licensed CPLEX. The scalability and M=7 supplement drivers retain their separate configurations. The archived experiments include the broad initial Phase 4 comparison, four additional informative profiles, repeated timings, literal-source checks, controls and policy audits. The research tables use the frozen extended selection, the full five-job M=7 replacement and the separately labeled scalability records. [Original results](results/original/README.md) · [Informative results](results/informative/README.md) · [All four tables](../../docs/RESULTS.md)
