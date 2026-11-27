using DecisionProgrammingAlgorithms
include("OriginalSources.jl")
records=Dict{String,Any}[]
for m in 1:3, seed in (11,25,26)
    x=generate_oil(m,seed)
    original=OriginalSources.original_rdp(OriginalSources.original_layout(x))
    truevalue=Float64(enumerate_oil(x).result.value)
    diff=original.value-truevalue
    push!(records,Dict("tests"=>m,"seed"=>seed,"original_nominal_value"=>original.value,
        "verified_physical_optimum"=>truevalue,"difference"=>diff,
        "agreement"=>isapprox(original.value,truevalue;atol=1e-7),
        "dataset"=>"independent_informative_v1","instance_sha256"=>instance_hash(x)))
end
@assert any(!r["agreement"] for r in records)
write_records(joinpath(@__DIR__,"..","..","..","experiments","results","original_formulation_audit.csv"),records)
println("Original formulation tested on nine informative inputs; discrepancies recorded.")
