# Recover the sequential original inputs

With `scripts/setup_external.jl`, obtain the exact sequential source pin in `external.lock.toml`. Replay the archived Gurobi seed streams, including the warm-up draw, in both Julia versions. Freeze the canonical rational inputs into a new directory.

```bash
julia +1.10.3 --startup-file=no --project=@stdlib problems/sequential_oil_wildcatter/scripts/table3_sequential/SourceGenerator.jl NEW_RAW_1103
julia --project=. problems/sequential_oil_wildcatter/scripts/table3_sequential/SourceGenerator.jl NEW_RAW_111
julia --project=. problems/sequential_oil_wildcatter/scripts/table3_sequential/freeze.jl NEW_RAW_1103 NEW_RAW_111 experiments/table3_sequential/frozen_julia1103
```

The historical audit verified agreement on 450 raw-array sets across Julia 1.10.3 and 1.11.7. Forty of the 400 retained instances form the original campaign catalog. M=8 is an explicitly documented continuation beyond the upstream loop's literal bound of seven. Checksums in the catalog identify the exact normalized inputs. Supplementary Gurobi timings and historical reproduction code remain in the private evidence. The recovery scripts execute only generation and freezing. [Catalog](../instances/original/catalog.csv)
