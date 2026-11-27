# Architecture and dependencies

```text
DecisionProgramming/
  AGENTS.md  RESEARCH_BACKGROUND.md  README.md  Project.toml  Manifest.toml  external.lock.toml
  src/
    DecisionProgrammingAlgorithms.jl
    core/  algorithms/  relaxations/  evaluation/  caching/  shared/
  problems/
    oil_wildcatter/
      code/{instances,evaluation,formulations,algorithms}/  scripts/  docs/  test/
      instances/{original,informative}/  results/{original,informative}/
    sequential_oil_wildcatter/
      code/{instances,evaluation,formulations,algorithms}/  scripts/  docs/  test/
      instances/{original,informative}/  results/{original,informative}/
    maintenance/
      code/  scripts/  docs/  test/  instances/phase3/  results/
  environments/cplex/  scripts/  docs/  test/  paper/
  external/                    separately checked out pinned references, local
  experiments/                 disposable working inputs and outputs, local
  local_archive/
    experiments/               original campaigns, raw inputs, results and logs
    references/  documentation/  legacy_code/  diagnostics/  cache/  logs/
    path-map.csv               original name, current location and original SHA-256
```

The Julia entry point includes the shared components and the problem files inside one module. The core defines exact probabilities, diagrams, policy fixings, evaluation and persistence. The generic IR-B&B implementations, structured oracle, context keys, cache and incremental snapshots live in `src/`. The maintenance constructors use these interfaces.

Both Oil problems share the ex-ante directory's physical Oil representation, serialization, passive report model, operating-value oracle, MILP diagnostics and parameterized RJT builder. Sequential Oil adds adaptive policies, evaluation, RDP and search. Ex-ante source adapters load the pinned local scripts at runtime. The sequential schedulers reuse the Phase 4 scheduler under the ex-ante problem. Original protocol hashes remain evidence for their historical source trees. Running the relocated code creates a new scientific fingerprint.

`scripts/` contains cross-problem setup and Oil result consolidation. The local campaign workspace uses the historical relative input names recorded in manifests. Preparation checks existing files before installing inputs. Raw archives and working files have separate paths. Public manifests, solver settings, exact file digests and per-job protocol references identify the inputs and execution context.

The private path map also covers ignored research files. Git objects, the index, nested repositories and original file permissions are preserved in the external full backup. The previous research branch remains local. The handwritten manuscript retains its historical figures and claims as supplied.
