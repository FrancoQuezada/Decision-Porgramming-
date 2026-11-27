# Phase 3 maintenance chains

The saved benchmark contains 405 measurements, five repetitions of each of 81 eligible case/variant combinations. The 22 cases span 18 physical diagrams and several relaxations. Seven enumerative timing cases exceeded the policy guard. The summary takes the median of the five durations and node counts within each case and variant. The frozen diagrams include both a byte checksum and the canonical diagram hash used by the algorithms. [Instance catalog](../instances/phase3/catalog.csv) · [Repetitions](results_by_instance.csv) · [Case medians](summary.csv)

Source records live in `local_archive/experiments/results/phase3/`. The environment records Julia 1.11.7, commit `3056c535cd4585f9110ce348b5d1f654e496e280` and a separate source hash. Validation queries, guard exclusions, reuse attribution and root bounds are preserved there. [Validation report](../docs/phase3_results.md)
