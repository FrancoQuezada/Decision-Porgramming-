using DecisionProgrammingAlgorithms, TOML

function consolidated_diagnostics(destination,seconds)
    0<seconds<=10 || error("correctness diagnostics require a limit in (0,10] seconds")
    ispath(destination) && error("refusing to overwrite existing diagnostics")
    configurations=((:combined_cir,:full_information),(:combined_cir,:legacy_nonsequential),(:cir,nothing))
    warm=generate_oil(2,71;states=2,costs=[0,0])
    for (variant,bound) in configurations
        solve_sequential_probing(warm;variant,bound,max_rows=100,time_limit=seconds)
    end
    mkpath(destination)
    root=normpath(joinpath(@__DIR__,"..","..","..",".."))
    for id in ("j03_m4","j01_m5")
        x=load_oil(joinpath(root,"experiments/table3_sequential/frozen_julia1103/instances",id*".toml"))
        reference=solve_sequential_dp(x)
        for (variant,bound) in configurations
            GC.gc()
            timed=@timed solve_sequential_probing(x;variant,bound,max_rows=typemax(Int),time_limit=seconds)
            r=timed.value
            @assert evaluate_policy(x,r.policy)==r.value
            @assert r.lower_bound<=reference.value<=r.upper_bound
            r.status==:optimal_exact && @assert r.value==reference.value
            row=Dict{String,Any}("instance_id"=>id,"instance_hash"=>instance_hash(x),
                "seed"=>x.metadata["seed"],"variant"=>string(variant),"status"=>string(r.status),
                "objective_exact"=>string(r.value),"reference_exact"=>string(reference.value),
                "reference_agreement"=>r.value==reference.value,"seconds_limit"=>seconds,
                "elapsed"=>timed.time,"allocated_bytes"=>timed.bytes,"julia_version"=>string(VERSION))
            bound!==nothing && (row["bound"]=string(bound))
            for name in fieldnames(SearchStats)
                variant==:cir && name in (:pruned_by_primary_bound,:pruned_by_cost_bound) && continue
                v=getfield(r.stats,name)
                v===nothing && continue
                row[string(name)]=name==:cir ? Dict(string(k)=>getfield(v,k) for k in fieldnames(CIRStats)) :
                    v isa Rational ? string(v) : v
            end
            label=variant==:cir ? "cir" : "$(variant)__$(bound)"
            file=joinpath(destination,"$(id)__$(label).toml"); temporary=file*".tmp"
            open(io->TOML.print(io,row;sorted=true),temporary,"w"); mv(temporary,file;force=false)
            println(id," ",label," ",r.status," nodes=",r.stats.visited," seconds=",timed.time)
        end
    end
end

if abspath(PROGRAM_FILE)==@__FILE__
    length(ARGS)==2 || error("usage: consolidated_diagnose.jl NEW_DIRECTORY SECONDS")
    consolidated_diagnostics(abspath(ARGS[1]),parse(Float64,ARGS[2]))
end
