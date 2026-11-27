using DecisionProgrammingAlgorithms,TOML
include("CPLEXConfig.jl")
root=normpath(joinpath(@__DIR__,"..","..","..",".."));records=Dict{String,Any}[]
function raw_input(path)
    d=TOML.parsefile(path)
    array(k)=reshape(reinterpret(Float64,parse.(UInt64,d[k]["column_major_uint64_hex"];base=16)),Tuple(d[k]["size"]))
    (O=collect(array("O")),S=collect(array("S")),T=collect(array("T")),V=collect(array("V")),U=collect(array("U")),scaler=d["scaler"])
end
for m in 1:3,j in 1:3
    id="A_m$(m)_i$(lpad(j,2,'0'))"
    x=load_oil(joinpath(root,"experiments","phase4","instances",id*".toml"))
    data=raw_input(joinpath(root,"experiments","phase4","original_raw",id*".toml"))
    for version in (:original,:corrected)
        raw=solve_paper_rdp(x;version,optimizer=CPLEXConfig.optimizer(),input=data)
        canonical=solve_paper_rdp(x;version,optimizer=CPLEXConfig.optimizer())
        push!(records,Dict("id"=>id,"version"=>string(version),"status"=>string(raw.status),
            "raw_value"=>raw.nominal_value,"canonical_value"=>canonical.nominal_value,
            "difference"=>raw.nominal_value-canonical.nominal_value))
        @assert isapprox(raw.nominal_value,canonical.nominal_value;atol=1e-7,rtol=1e-9)
    end
end
write_records(joinpath(root,"experiments","results","phase4","literal_source_diagnostic.csv"),records)
println("Literal upstream Float64 inputs checked on ",length(records)," model runs")
