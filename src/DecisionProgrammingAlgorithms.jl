module DecisionProgrammingAlgorithms

using Random, SHA, TOML, DelimitedFiles
using JuMP, HiGHS
import MathOptInterface as MOI
import DecisionProgramming

include("core/Interfaces.jl")
include("core/Exact.jl")
include("../problems/oil_wildcatter/code/instances/OilWildcatter.jl")
include("../problems/oil_wildcatter/code/evaluation/OilEvaluation.jl")
include("../problems/sequential_oil_wildcatter/code/instances/SequentialOilPolicies.jl")
include("../problems/sequential_oil_wildcatter/code/evaluation/SequentialOilEvaluation.jl")
include("../problems/oil_wildcatter/code/algorithms/ProbingIRBB.jl")
include("../problems/sequential_oil_wildcatter/code/algorithms/SequentialProbingIRBB.jl")
include("../problems/sequential_oil_wildcatter/code/algorithms/SequentialCIR.jl")
include("../problems/oil_wildcatter/code/formulations/OilRDP.jl")
include("../problems/oil_wildcatter/code/formulations/OilMILPDiagnostics.jl")
include("../problems/sequential_oil_wildcatter/code/formulations/SequentialOilRDP.jl")
include("../problems/oil_wildcatter/code/formulations/OilRJT.jl")
include("../problems/oil_wildcatter/code/formulations/PaperOilRDP.jl")
include("core/InfluenceDiagrams.jl")
include("core/DiagramPersistence.jl")
include("evaluation/PolicyEvaluation.jl")
include("relaxations/InformationRelaxation.jl")
include("algorithms/IRBB.jl")
include("evaluation/StructuredOptimization.jl")
include("../problems/maintenance/code/GeneralDPInstances.jl")
include("caching/ContextKeys.jl")
include("caching/SubproblemCache.jl")
include("caching/IncrementalUpdates.jl")
include("algorithms/CachedIRBB.jl")
include("shared/Experiments.jl")

end
