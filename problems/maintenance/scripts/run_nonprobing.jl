using DecisionProgrammingAlgorithms
records=Dict{String,Any}[]
idwarm=maintenance_instance()
for extra in (Dict{Int,Vector{Int}}(),Dict(3=>[2]))
    rwarm=InformationRelaxation(idwarm,extra)
    solve_irbb(rwarm)
    upper_bound(rwarm,PartialPolicy())
end
enumerate_policies(idwarm)
evaluate_policy(idwarm,enumerate_policies(idwarm).policy,VariableEliminationEvaluator([3,2,1]))
for seed in 0:9, relaxation in ("none","reveal_X")
    id=maintenance_instance(;seed)
    extra=relaxation=="none" ? Dict{Int,Vector{Int}}() : Dict(3=>[2])
    r=InformationRelaxation(id,extra)
    exact=enumerate_policies(id)
    a=@timed solve_irbb(r)
    roottimed=@timed upper_bound(r,PartialPolicy())
    root=roottimed.value
    audit=validate_policy_bounds(r)
    @assert exact.value==a.value.value
    fixed=exact.policy
    ev=@timed evaluate_policy(id,fixed)
    ve=@timed evaluate_policy(id,fixed,VariableEliminationEvaluator([3,2,1]))
    @assert ev.value==ve.value==exact.value
    relaxation=="none" && @assert audit.largest_slack==0
    push!(records,Dict("seed"=>seed,"relaxation"=>relaxation,
        "objective"=>Float64(exact.value),"root_upper_bound"=>Float64(root),
        "root_slack"=>Float64(root-exact.value),"partial_nodes_checked"=>audit.nodes,
        "max_bound_slack"=>Float64(audit.largest_slack),"search_nodes"=>a.value.stats.visited,
        "relaxed_policy_evaluations"=>a.value.stats.bound_policy_evaluations,
        "bound_time"=>a.value.stats.bound_time,"root_bound_time"=>roottimed.time,
        "incumbent_evaluations"=>a.value.stats.evaluations,
        "pruned"=>a.value.stats.pruned,"total_time"=>a.time,"allocated_bytes"=>a.bytes,
        "enumeration_evaluation_time"=>ev.time,"variable_elimination_time"=>ve.time,
        "policy"=>string(sort(collect(fixed.actions);by=first))))
end
write_records(joinpath(@__DIR__,"..","..","..","experiments","results","nonprobing.csv"),records)
println("Validated ten non-probing instances, two information sets and 540 partial-policy bounds.")
