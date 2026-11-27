using Test, DecisionProgrammingAlgorithms
import MathOptInterface as MOI
using Random

include("../problems/oil_wildcatter/test/inputs.jl")

include("phase3_structured.jl")
include("phase3_cache.jl")
include("phase3_incremental.jl")
include("phase3_edgecases.jl")
include("../problems/sequential_oil_wildcatter/test/sequential_oil.jl")
include("../problems/sequential_oil_wildcatter/test/sequential_irbb_variants.jl")
include("../problems/sequential_oil_wildcatter/test/sequential_cir.jl")
include("../problems/sequential_oil_wildcatter/test/sequential_cir_consolidated.jl")
if isfile(joinpath(@__DIR__,"..","external","Decision-Programming-new-formulation-sequential","Final codes","oil_new_seq_Gurobi.jl"))
    include("../problems/sequential_oil_wildcatter/test/table3_pipeline.jl")
else
    @info "Optional Table 3 source-stream checks require the separate pinned sequential source"
end

include("../problems/oil_wildcatter/test/exactness.jl")

include("../problems/maintenance/test/policy_bounds.jl")

include("../problems/oil_wildcatter/test/references.jl")
