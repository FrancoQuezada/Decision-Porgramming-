# Decision Programming Algorithms

One Julia package for research on finite influence diagrams under expected utility. Each problem owns its material, from mathematical formulation to frozen inputs and experimental results. The ex-ante and sequential Oil studies use different information structures. The maintenance examples exercise partial-policy bounds on small non-probing diagrams.

| Problem | Decision and information | Results |
| --- | --- | --- |
| [Extended Oil Wildcatter](problems/oil_wildcatter/README.md) | Select a portfolio before any reports, then decide whether to drill | [Original](problems/oil_wildcatter/results/original/README.md) · [Informative](problems/oil_wildcatter/results/informative/README.md) |
| [Sequential Extended Oil Wildcatter](problems/sequential_oil_wildcatter/README.md) | Select each test after observing earlier reports | [Original](problems/sequential_oil_wildcatter/results/original/README.md) · [Informative](problems/sequential_oil_wildcatter/results/informative/README.md) |
| [Maintenance](problems/maintenance/README.md) | Earlier actions change failure probabilities under limited information | [Phase 3](problems/maintenance/results/README.md) |

## Run from the repository root

The root manifest uses Julia 1.11.7 and HiGHS. Package loading keeps the existing public functions and types.

```bash
julia --project=. -e 'using Pkg; Pkg.instantiate(); Pkg.test()'
julia --project=. problems/oil_wildcatter/scripts/examples/probing.jl 4 26
julia --project=. problems/maintenance/scripts/examples/nonprobing.jl C
python3 scripts/consolidate_results.py
python3 problems/maintenance/scripts/consolidate.py
```

The last two commands rebuild the summary tables from the distributed observations. To recover detail from the private archive, pass `--from-archive`. To stage campaign inputs in the ignored runtime directory, run `python3 scripts/prepare_workspace.py`. Published informative instances can also be passed directly to `load_oil`.

Original-source adapters need the exact commits in `external.lock.toml`. Run `julia --project=. scripts/setup_external.jl` to obtain them separately. The optional CPLEX environment requires a local IBM installation. [CPLEX setup](docs/cplex_environment.md)

## Research record

- [Architecture and dependencies](docs/architecture.md)
- [Scientific inventory and verification status](docs/STATUS.md)
- [Four experimental tables and aggregation rules](docs/RESULTS.md)
- [Mathematical formulation](docs/mathematical_formulation.md), [general algorithms](docs/algorithms.md) and [literature](docs/literature.md)
- [Structured relaxation](docs/structured_relaxation.md), [context equivalence](docs/context_equivalence.md), [hash-based reuse](docs/hash_based_reuse.md) and [incremental bounds](docs/incremental_bounds.md)
- [Working manuscript](paper/main.tex) and [research background](RESEARCH_BACKGROUND.md)

The specialized Oil certificates use the represented rational probability model. The general partial-policy prototype preserves causal kernels and fixed actions at all augmented histories. Its enumerative fallback can be exponential. Solver certificates follow the recorded tolerances and policy-validation rules of each campaign.
