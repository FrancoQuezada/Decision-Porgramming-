# Sequential Oil Wildcatter

A test decision observes the earlier reports. Skip emits N/A with probability one. The terminal drilling rule observes the whole report history. Ex-ante and sequential policies share the prior, geology, report kernels, costs and terminal reward.

- **RDP** retains every action/report observable segment, including structural zeros. It has one action constraint per testing and drilling row, compatibility inequalities, and capacity one per complete report history. The positive utility shift is subtracted after solving, and the recovered binary chart is evaluated with the original kernels. The Big-M and coefficients are those of the dense CPLEX implementation.
- **RJT** uses the shared package diagram with sequential information arcs. It retains the validated local Float64 objective correction for the package's Float32 utility storage and reevaluates each recovered policy exactly.
- **IR-B&B CIR** uses the consolidated rational U/L search. See [CIR recurrence and certificates](sequential_cir_incremental.md).
- **Independent exact DP** propagates joint geological and oil beliefs through the original causal system. It provides small-instance reference optima for validation.

The RDP constraints implement the observable-segment formulation from equations (8a)–(8f). The package RJT comparison uses the actual formulation and objective documented in the earlier reproduction audit. [Terho et al., 2026](https://arxiv.org/abs/2601.08460v2) · [Pinned DecisionProgramming.jl source](https://github.com/gamma-opt/DecisionProgramming.jl/tree/105a25ee898cc806db65d5b475e4f1a613265653)
