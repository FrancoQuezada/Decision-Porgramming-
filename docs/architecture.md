# Architecture and dependencies

```text
DecisionProgramming/
  src/
    DecisionProgrammingAlgorithms.jl
    core/ algorithms/ evaluation/ relaxations/ caching/ shared/
  problems/
    oil_wildcatter/
      code/{algorithms,evaluation,formulations,instances}/
      instances/{original,informative}/ results/{original,informative}/ scripts/ docs/ test/
    sequential_oil_wildcatter/
      code/{algorithms,evaluation,formulations,instances}/
      instances/{original,informative}/ results/{original,informative}/ scripts/ docs/ test/
    maintenance/
      code/ instances/ results/ scripts/ docs/ test/
  environments/cplex/
  scripts/campaign/
  docs/ test/ paper/
  external/ experiments/ local_archive/
```

The shared package loader keeps one exact finite-diagram core and three problem modules organized by file. Both Oil problems share their physical instance, the same RJT implementation and exact utilities. The ex-ante portfolio algorithm and the sequential U/L algorithm each use their own testing information structure. Maintenance retains its separate partial-policy and structured-bound tests.

`scripts/campaign/` holds the active planner, Linux scheduler, RSS monitoring, source fingerprint and Julia worker. It obtains its inputs from the chosen catalog. CIR needs the root Julia environment and the instance files. MILP workers use the optional CPLEX environment. Corrected ex-ante RDP additionally reads the pinned external source. Plan and resume use the same fingerprint for inputs, package files, solver settings and worker sources. Runtime records go to `experiments/`.

`local_archive/algorithm_versions/` contains the pre-cleanup source, tests, manuscript and detailed CSVs. The existing raw campaign evidence stays under `local_archive/experiments/`. The active exports use provenance paths and digests for audit. `python3 scripts/consolidate_results.py` needs only the distributed CSVs. The `--from-archive` option rebuilds active detail from private evidence. The earlier full selection is reproducible in an extracted copy of the verified backup.
