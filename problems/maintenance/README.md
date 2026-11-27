# Maintenance under partial observation

An early maintenance action changes the chance of failure. Later operating actions observe only their declared information sets, which can include remembered actions, physical states or noisy passive reports. Each information relaxation lifts every fixed action to the corresponding augmented histories and retains the original transition kernels.

The two-decision demonstrator and generated chains use the shared enumerative partial-policy IR-B&B (A), structured optimization (B), exact hash-based reuse (C) and dependency-directed incremental bounds (D). Structured variants require the documented support conditions. The exhaustive oracle provides a reference on small diagrams. The examples establish small-instance correctness within the tested structures.

From the root, run `julia --project=. problems/maintenance/scripts/examples/nonprobing.jl D`. The Phase 3 drivers and `scripts/config/phase3.toml` under this problem specify generation, validation, repetitions and method order. To reproduce a future campaign in a fresh workspace, first run `python3 scripts/prepare_workspace.py`, then `julia --project=. problems/maintenance/scripts/run_phase3.jl`. To rebuild saved summary tables alone run `python3 problems/maintenance/scripts/consolidate.py`.

[Phase 3 results](results/README.md) · [Experimental design and support limits](docs/phase3_results.md) · [Structured recurrence](../../docs/structured_relaxation.md)
