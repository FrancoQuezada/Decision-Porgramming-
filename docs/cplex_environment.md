# Optional CPLEX environment

Run from the repository root.

```bash
julia scripts/setup_cplex.jl
julia --project=environments/cplex scripts/verify_cplex.jl
```

Set `CPLEX_STUDIO_BINARIES` to the directory that contains the native CPLEX library when needed. The verifier checks native optimizer availability and runs two MILPs, including one with 1,100 binary variables. The vendor installation and commercial license are separate dependencies. The root environment uses HiGHS for portable tests.

Active benchmark MILPs use the CPLEX-Default configuration in [campaign.toml](../environments/cplex/campaign.toml). It specifies one solver thread, default tolerances and the recorded memory controls. The worker uses a full-procedure budget and the parent scheduler monitors process memory. CPLEX verification uses its own test settings. Historic solver profiles and their original job records reside in the private archive.
