include("../problems/oil_wildcatter/scripts/phase4/CPLEXConfig.jl")
root=normpath(joinpath(@__DIR__,".."))
result=CPLEXConfig.verify(output=joinpath(root,"experiments","results","phase4","cplex_verification.toml"))
println("CPLEX ",result["cplex_native"]," / CPLEX.jl ",result["cplex_jl"],
    ": MILP, parameters and >1000-variable license checks passed.")
