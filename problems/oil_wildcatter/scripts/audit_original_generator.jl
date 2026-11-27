using DecisionProgrammingAlgorithms, DelimitedFiles, TOML
include("OriginalSources.jl")
records=Dict{String,Any}[]
for m in 1:5
    seeds=Int.(vec(readdlm(joinpath(OriginalSources.REF,"Results","oil","seeds_$m.csv"),',')))
    for seed in seeds[1:3]
        d=OriginalSources.original_data(m,seed)
        x=OriginalSources.as_oil(d)
        e=OilEvaluator(x)
        fs=[operating_value(e,mask) for mask in UInt64(0):full_mask(x)]
        s_equal=all(d.S[o,:]==d.S[1,:] for o in 1:3)
        r_equal=all(d.T[i,1,s,:]==d.T[1,1,1,:] for i in 1:m,s in 1:3)
        cost_equal=all(d.V[1,i]==d.V[1,1] for i in 1:m)
        @assert s_equal && r_equal && cost_equal
        @assert all(f==fs[1] for f in fs)
        @assert solve_probing(x).policy.tests==0
        push!(records,Dict("tests"=>m,"seed"=>seed,"geology_rows_equal"=>s_equal,
            "report_rows_and_tests_equal"=>r_equal,"test_costs_equal"=>cost_equal,
            "portfolios_checked"=>length(fs),"operating_value_min"=>Float64(minimum(fs)),
            "operating_value_max"=>Float64(maximum(fs)),"exact_information_gain"=>string(maximum(fs)-minimum(fs)),
            "selected_mask"=>0,"instance_sha256"=>instance_hash(x)))
    end
end
path=joinpath(@__DIR__,"..","..","..","experiments","results","original_generator_audit.csv")
write_records(path,records)
println("Audited ",length(records)," original instances: ",abspath(path))
