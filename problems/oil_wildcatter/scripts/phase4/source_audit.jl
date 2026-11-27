using DecisionProgrammingAlgorithms,TOML
root=normpath(joinpath(@__DIR__,"..","..","..",".."));records=Dict{String,Any}()
for version in (:original,:corrected)
    d=derive_paper_model(version)
    records[string(version)]=Dict("source_sha256"=>d.source_sha256,
        "mathematical_fingerprint"=>d.mathematical_fingerprint,
        "source_mathematical_fingerprint"=>d.source_mathematical_fingerprint,
        "correction_counts"=>Dict(string(k)=>v for (k,v) in d.counts))
end
open(io->TOML.print(io,records;sorted=true),joinpath(root,"experiments","results","phase4","source_transformation.toml"),"w")
