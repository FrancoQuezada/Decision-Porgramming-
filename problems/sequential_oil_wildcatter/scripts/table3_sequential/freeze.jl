using DecisionProgrammingAlgorithms, TOML, SHA
include("SourceGenerator.jl")
sha(path)=bytes2hex(sha256(read(path)))
function atomic_toml(path,data)
    mkpath(dirname(path)); temp=path*".tmp.$(getpid())"
    open(io -> TOML.print(io,data;sorted=true),temp,"w")
    mv(temp,path;force=true); path
end

function freeze(historical,native,dest)
    ispath(dest) && error("frozen destination already exists; no overwrite")
    h=TOML.parsefile(joinpath(historical,"manifest.toml"))
    n=TOML.parsefile(joinpath(native,"manifest.toml"))
    h["julia"]=="1.10.3" || error("historical-compatible mode must use Julia 1.10.3")
    nmap=Dict(r["id"]=>r for r in n["records"])
    length(h["records"])==450==length(nmap) || error("incomplete 50-seed, M=1..8 replay")
    equal=0; records=Dict{String,Any}[]
    mkpath(joinpath(dest,"instances")); mkpath(joinpath(dest,"raw"))
    for r in h["records"]
        equal += r["array_sha256"]==nmap[r["id"]]["array_sha256"]
        rawfile=joinpath(historical,r["file"])
        sha(rawfile)==r["file_sha256"] || error("modified replay file")
        raw,meta=Table3SourceGenerator.read_raw(rawfile)
        r["warmup"] && continue
        m=r["M"]; id=r["id"]
        all(raw.U[:,2].==100) && all(raw.V[2,:].==50*m) || error("unexpected utility baseline")
        offset=100+50*m*m
        metadata=Dict{String,Any}("generator"=>"pinned-source-shared-stream-v1",
            "generation_mode"=>"julia-1.10.3-source-replay","seed"=>r["archived_seed"],
            "seed_id"=>r["seed_id"],"source_commit"=>r["source_commit"],
            "generator_implementation_sha256"=>r["generator_implementation_sha256"],
            "generator_expression_sha256"=>r["generator_expression_sha256"],
            "raw_array_sha256"=>r["array_sha256"],"source_iteration"=>r["iteration"],
            "within_pinned_loop"=>r["within_pinned_loop"],"original_utility_offset"=>offset)
        x=OilInstance(raw.O,raw.S,raw.T[:,1,:,2:4],raw.U[:,1]-raw.U[:,2],raw.V[2,:]-raw.V[1,:];metadata)
        file=joinpath("instances",id*".toml"); save_oil(joinpath(dest,file),x)
        instance_hash(load_oil(joinpath(dest,file)))==instance_hash(x) || error("snapshot round-trip")
        copied=joinpath("raw",id*".toml"); cp(rawfile,joinpath(dest,copied))
        normalization=max(maximum(abs.(Float64.(x.prior)-raw.O)),
            maximum(abs.(Float64.(x.geology)-raw.S)),maximum(abs.(Float64.(x.reports)-raw.T[:,1,:,2:4])))
        push!(records,Dict{String,Any}("id"=>id,"M"=>m,"seed_id"=>r["seed_id"],
            "archived_seed"=>r["archived_seed"],"instance_file"=>file,"raw_file"=>copied,
            "instance_sha256"=>instance_hash(x),"file_sha256"=>sha(joinpath(dest,file)),
            "raw_file_sha256"=>sha(joinpath(dest,copied)),"raw_array_sha256"=>r["array_sha256"],
            "original_utility_offset"=>offset,"within_pinned_loop"=>r["within_pinned_loop"],
            "max_float64_normalization_delta"=>normalization))
    end
    length(records)==400 || error("expected 400 instances")
    audit=Dict{String,Any}("historical_julia"=>h["julia"],"native_julia"=>n["julia"],
        "equal_raw_array_sets"=>equal,"compared_raw_array_sets"=>450,
        "all_bits_equal"=>equal==450,"retained_instances"=>400,"discarded_warmups"=>50,
        "source_scripts_max_M"=>7,"M8_status"=>"explicit continuation of the source stream beyond literal No=7",
        "historical_identity_limit"=>"No historical raw-array archive supplied; agreement is against source replay in Julia 1.10.3.",
        "canonical_input_semantics"=>"OilInstance converts and exactly normalizes supplied Float64 probability rows. Original Float64 arrays retained separately.",
        "historical_manifest_sha256"=>sha(joinpath(historical,"manifest.toml")),
        "native_manifest_sha256"=>sha(joinpath(native,"manifest.toml")))
    atomic_toml(joinpath(dest,"generation_audit.toml"),audit)
    manifest=Dict("format"=>"table3-frozen-v1","source_commit"=>h["source_commit"],
        "records"=>records,"source_hashes"=>h["source_hashes"],"audit"=>audit)
    atomic_toml(joinpath(dest,"manifest.toml"),manifest)
    write_records(joinpath(dest,"instances.csv"),records)
    println("Frozen 400 exact snapshots; bitwise raw agreement: ",equal,"/450")
    dest
end


if abspath(PROGRAM_FILE)==@__FILE__
    length(ARGS)==3 || error("freeze.jl HISTORICAL_REPLAY NATIVE_REPLAY NEW_CATALOG")
    freeze(ARGS...)
end
