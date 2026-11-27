# Agent instructions: DecisionProgrammingAlgorithms

Read `RESEARCH_BACKGROUND.md` completely before editing code. Treat it as research context and implementation boundaries, **not** as a replacement for the original papers.

## Scientific safeguards

- Maintain the distinction between a **probing-specific IR-B&B** (mathematically specified and preliminarily piloted in Python for ex-ante Oil Wildcatter) and a **general exact algorithm for Decision Programming** (research hypothesis, not yet validated).
- A DP "path" is an assignment of states, not automatically a shortest directed graph path.
- Never claim that revealing information provides a valid bound without explicitly preserving the original feasible policy set, fixed policy actions and causal probability kernels.
- Never claim computational superiority or scientific novelty without reproducible tests and literature comparison.
- Confirm actual code and formulas from the 2022/2026 papers and official Julia repositories; document discrepancies.

## Engineering safeguards

- Write new optimization code in Julia using reproducible packages; default to free/open solver support where feasible.
- Clone original repositories as pinned, read-only references; avoid modifying their code or pushing externally.
- Audit the suspected repeated-seed generator issue in the original Oil Wildcatter Julia scripts before relying on their instances.
- Create an independently generated informative test set and exhaustive small-instance validation.
- Keep objective-value shifts and experimental timing conventions consistent across IR-B&B, RDP, and enumeration.
- Implement the first Oil Wildcatter specialization completely before claiming broader algorithmic generality.
- Maintain automated exactness / bound-validity tests and a running `docs/STATUS.md` of evidence and unresolved issues.

## Deliverable priority

1. Reproducible baseline, source audit and environment.
2. Correct and tested Julia IR-B&B for ex-ante Oil Wildcatter.
3. Consistent independent RDP vs IR-B&B tests on exactly identical informative instances.
4. Small non-probing influence diagram / partial-policy bound proof-of-concept.
5. Extended research algorithms **only after** mathematical validation.

Do not create a remote repository or push changes without explicit authorization.

## Problem-oriented repository

- Keep a single Julia package. Put shared finite-diagram operations in `src/`, and place problem models, algorithms, generators, drivers, tests and method notes in the corresponding `problems/<name>/` directory. The Oil physical representation and RJT builder serve both Oil problems.
- Use `test/runtests.jl` as the Julia validation entry point. Changes to package sources must be covered by campaign source fingerprints. Run source-dependent tests with the separately pinned references.
- Treat `local_archive/` as immutable evidence. Use `experiments/` for runtime inputs and new output directories. Preserve historical records and their checksums. Record the cohort, solver settings, timing scope, input identity and physical certification before combining observations.
- Update `docs/STATUS.md` and the problem result READMEs when new evidence arrives. Keep cited external tables apart from local observations. Publish original instance catalogs and recovery mechanisms where redistribution permission is undetermined. Keep raw third-party inputs, local settings and source checkouts outside Git.
- Use the existing publication allowlist. Review tracked removals as well as new files. Leave commits and remote publication to the owner unless separately authorized.

- Keep one active RDP and one shared RJT formulation for each Oil information structure. Ex-ante Oil uses the Corrected RDP and `solve_probing`. Sequential Oil uses dense RDP and the 12 November U/L `solve_sequential_cir`. Keep independent enumeration and DP as validation.
- Keep prior variants, papers' timing tables and retired solver configurations in the local evidence. Future active campaigns use `scripts/campaign/run.py` and a fresh output path. Rebuild publication tables from certified physical observations of the active methods.
