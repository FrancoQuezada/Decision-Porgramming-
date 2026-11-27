using Test, DecisionProgrammingAlgorithms
import MathOptInterface as MOI
using Random

include("../problems/oil_wildcatter/test/inputs.jl")

include("phase3_structured.jl")
include("phase3_cache.jl")
include("phase3_incremental.jl")
include("phase3_edgecases.jl")
include("../problems/sequential_oil_wildcatter/test/sequential_oil.jl")
include("../problems/sequential_oil_wildcatter/test/sequential_cir.jl")
include("../problems/sequential_oil_wildcatter/test/sequential_cir_consolidated.jl")
include("../problems/oil_wildcatter/test/exactness.jl")

include("../problems/maintenance/test/policy_bounds.jl")

include("../problems/oil_wildcatter/test/references.jl")
