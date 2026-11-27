# CPLEX experiment environment

Phase 4 uses a separate, locked environment so the root environment and previous
HiGHS tests remain usable without IBM software. Run from the repository root:

```bash
julia scripts/setup_cplex.jl
julia --project=environments/cplex scripts/verify_cplex.jl
```

Setup discovers installed libraries under `/opt/ibm/ILOG` or `/opt/IBM/ILOG`.
For another installation set `CPLEX_STUDIO_BINARIES` to the directory containing
the CPLEX shared library before setup. This machine uses
`/opt/ibm/ILOG/CPLEX_Studio2211/cplex/bin/x86-64_linux`.
The installation and a valid IBM license are external prerequisites, not bundled.
CPLEX.jl's build records the discovered library; the variable need not remain set
when that built package already points to the installation.

The verification artifact is
`experiments/results/phase4/cplex_verification.toml`: Julia 1.11.7,
CPLEX.jl 1.1.1, native CPLEX 22.1.1, JuMP 1.32.1, MOI 1.54.0.
Both a two-binary-variable MILP (objective 2) and a 1,100-binary-variable MILP
(objective 550) terminated optimally. This verifies the exercised license,
including a size beyond the Community Edition variable cap, rather than making
an unrestricted assertion about license capacity.

`problems/oil_wildcatter/scripts/phase4/CPLEXConfig.jl` is the shared parameter configuration:
one solver thread, wall-clock time, relative gap 0, absolute gap 1e-9,
integrality and primal feasibility tolerances 1e-9, random seed 0, output off,
work memory 512 MB and tree memory 1,024 MB. The run budget is set per experiment.
Both source versions receive exactly the same optimizer factory.
The verifier reads these attributes back from CPLEX. A parent process also guards
total time and resident memory, including construction before CPLEX starts.

The original optimizer is attached after model construction; this pattern is
preserved. Changing the solver and extracting results are separate from the
explicit mathematical source corrections. These runs cannot reproduce the
published Gurobi timings.

Primary interface documentation:
[CPLEX.jl](https://github.com/jump-dev/CPLEX.jl) and
[IBM termination parameters](https://www.ibm.com/docs/en/icos/22.1.1?topic=optimizer-terminating-mip-optimization).
