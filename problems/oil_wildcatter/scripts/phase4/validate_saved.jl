using DecisionProgrammingAlgorithms,TOML
root=normpath(joinpath(@__DIR__,"..","..","..",".."));out=joinpath(root,"experiments","results","phase4")
records=Dict{String,Any}[]
for file in sort(readdir(joinpath(out,"runs");join=true))
    endswith(file,".toml") || continue
    r=TOML.parsefile(file)
    get(r,"role","")=="measured" && get(r,"mode","")=="main" || continue
    haskey(r,"policy") || continue
    x=load_oil(joinpath(root,r["instance"]));@assert instance_hash(x)==r["instance_hash"]
    p=r["policy"];mask=parse(UInt64,p["test_mask"])
    rule=Dict{Tuple,Bool}(Tuple(a["reports"])=>a["drill"] for a in p["drilling_rule"])
    policy=OilPolicy(mask,rule);v=evaluate_policy(x,policy)
    @assert string(v)==r["policy_value_exact"]
    @assert selected_tests(x,mask)==p["selected_tests"]
    push!(records,Dict("run_id"=>r["run_id"],"algorithm"=>r["algorithm"],"id"=>r["id"],
        "instance_hash"=>r["instance_hash"],"policy_value_exact"=>string(v),"valid"=>true))
end
isempty(records) || write_records(joinpath(out,"saved_policy_validation.csv"),records)
println("Independently reloaded and reevaluated ",length(records)," saved policies")
