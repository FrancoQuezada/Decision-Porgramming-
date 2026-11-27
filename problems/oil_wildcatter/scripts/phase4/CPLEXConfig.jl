module CPLEXConfig
using JuMP,CPLEX,TOML
import MathOptInterface as MOI

function attributes(;time_limit=60.0)
    ["CPXPARAM_Threads"=>1,"CPXPARAM_TimeLimit"=>Float64(time_limit),
        "CPXPARAM_ClockType"=>2,"CPXPARAM_MIP_Tolerances_MIPGap"=>0.0,
        "CPXPARAM_MIP_Tolerances_AbsMIPGap"=>1e-9,
        "CPXPARAM_MIP_Tolerances_Integrality"=>1e-9,
        "CPXPARAM_Simplex_Tolerances_Feasibility"=>1e-9,
        "CPXPARAM_WorkMem"=>512.0,"CPXPARAM_MIP_Limits_TreeMemory"=>1024.0,
        "CPXPARAM_RandomSeed"=>0,"CPXPARAM_ScreenOutput"=>0]
end
optimizer(;time_limit=60.0)=optimizer_with_attributes(CPLEX.Optimizer,attributes(;time_limit)...)

function verify(;output=nothing)
    model=Model(optimizer(time_limit=10.0))
    @variable(model,x,Bin);@variable(model,y,Bin)
    @constraint(model,x+y<=1);@objective(model,Max,2x+y)
    optimize!(model)
    @assert termination_status(model)==MOI.OPTIMAL && objective_value(model)==2
    @assert value(x)==1 && value(y)==0
    # A tiny MILP alone would not detect a community-edition size restriction.
    large=Model(optimizer(time_limit=10.0))
    @variable(large,z[1:1100],Bin);@constraint(large,sum(z)<=550)
    @objective(large,Max,sum(z));optimize!(large)
    @assert termination_status(large)==MOI.OPTIMAL && objective_value(large)==550
    params=Dict{String,Any}(k=>get_optimizer_attribute(model,k) for (k,_) in attributes(time_limit=10.0))
    result=Dict{String,Any}("status"=>"passed","julia"=>string(VERSION),
        "cplex_jl"=>string(pkgversion(CPLEX)),"jump"=>string(pkgversion(JuMP)),
        "moi"=>string(pkgversion(MOI)),"cplex_native"=>MOI.get(backend(model),MOI.SolverVersion()),
        "library"=>CPLEX.libcplex,"library_directory"=>dirname(CPLEX.libcplex),
        "CPLEX_STUDIO_BINARIES"=>get(ENV,"CPLEX_STUDIO_BINARIES",""),
        "tiny_objective"=>objective_value(model),"large_objective"=>objective_value(large),
        "over_1000_variables"=>true,"parameters"=>params)
    if !isnothing(output)
        mkpath(dirname(output));open(io->TOML.print(io,result;sorted=true),output,"w")
    end
    result
end
end
