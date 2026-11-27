# Instance generation and datasets

The preserved upstream generator is loaded from the pinned source AST by
`problems/oil_wildcatter/scripts/OriginalSources.jl`. It is not reimplemented with a changed RNG and is
never described as an informative synthetic generator. Original seeds remain in
the ignored read-only external checkout. Julia 1.11.7's `Xoshiro` is recorded;
the original repository has no Manifest or Julia version pin.

`generate_oil(m,seed;...)` is independent generator v1. It creates a single
`Xoshiro(seed)` and advances it across draws. Prior and conditional rows are
normalized; geology has a boosted diagonal. A report is a mixture of a shared
per-test noise distribution and an accurate mapped state. Options include oil/
geology state count, report count, prior, geology kernel, report kernel, scalar
or per-test accuracy, explicit costs, drilling cost and state rewards.

Classes:

| Class | Construction | Purpose |
|---|---|---|
| informative | State-dependent reports, default accuracy 0.8 | Nonzero information gains |
| uninformative | Identical conditional report rows for every S | Zero-information control |
| heterogeneous | Informative reports, broader test-cost range | Different cost/value ratios |
| redundant | Every test deterministically reports the same mapped S | Redundant information control |

All classes preserve `O→S`, `(S,T_i)→R_i` and conditional independence of reports
given S. The redundant class has correlated reports marginally through S; it
does not add report-to-report arcs. General correlated report kernels or tests
that alter geology would require another model and a new specialization proof.

Default rewards span 0 to 240 with drilling cost 100; these are explicitly
synthetic settings, not the paper's numerical instances. A balanced prior and
informative geology ensure the tests can change downstream actions on many
instances, but informative signals need not have positive economic value for
every reward/cost configuration. Accuracy zero is permitted as a control. If
different state counts map multiple geological states to the same report label,
that coarsening is intentional and stored in the exact instance.

Exact rational rows, utilities, costs and generator metadata are serialized to
TOML (`oil-exact-v1`), with deterministic SHA-256 over sorted TOML content.
The benchmark runner serializes each instance *once*, then passes the same object
to all algorithms. Tests verify normalization, nonnegative values, dimensions,
effective report dependence on O, deterministic regeneration and round trips.
Numerical configuration values and the seed are recorded; exact arrays, rather
than a claim about Julia RNG stability across versions, are the replay source.

`maintenance_instance(seed=...)` generates small non-probing transition kernels:
failure probability is 0.35–0.65 without maintenance, 0.05–0.20 with maintenance,
using exact integer percentages. Maintenance costs 8; operating earns 30 without
failure and loses 70 with failure; the safe action earns 3. D2 remembers D1 but
does not observe failure. There are 3 original binary policy rows, 8 complete
policies, and 27 partial policies. Revealing failure yields 5 binary rows and
32 relaxed policies at the root.
