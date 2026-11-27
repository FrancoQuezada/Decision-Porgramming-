include("../problems/oil_wildcatter/scripts/phase4/CPLEXConfig.jl")
result=CPLEXConfig.verify()
println("CPLEX ",result["cplex_native"]," / CPLEX.jl ",result["cplex_jl"],
    ": MILP, parameters and >1000-variable license checks passed.")
