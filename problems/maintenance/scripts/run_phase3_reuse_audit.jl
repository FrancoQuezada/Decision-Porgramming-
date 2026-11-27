include("Phase3Experiments.jl")
using DecisionProgrammingAlgorithms,TOML

"""Attribute saved recurrence work to within-query versus cross-node reuse.
Replay the same B&B queries; clear one exact cache before each bound and retain
the other across bounds. This is a work-count ablation, not another timing test.
"""
function audit_reuse(root,configpath)
    cfg=TOML.parsefile(configpath);records=Dict{String,Any}[]
    for spec in Phase3Experiments.cases(cfg)
        label="d$(spec.stages)_s$(spec.seed)_$(spec.pattern)_$(spec.information)"
        file=joinpath(root,"experiments","instances","phase3","d$(spec.stages)_s$(spec.seed)_$(spec.pattern).toml")
        id=load_diagram(file);r=chain_relaxation(id;information=spec.information)
        row=Dict{String,Any}("case"=>label,"instance_sha256"=>diagram_hash(id))
        if !structured_support(r).supported
            row["status"]="unsupported_enumerative_fallback"
            push!(records,row);continue
        end
        baseline=solve_reuse_irbb(r;variant=:B,trace=true)
        local_cache=cached_oracle(r);shared_cache=cached_oracle(r)
        ks=policy_keys(id)
        for node in baseline.trace
            p=PartialPolicy(Dict(ks[i]=>a for (i,a) in enumerate(node.fixings) if a!=0))
            clear_cache!(local_cache.reuse.cache)
            @assert upper_bound(local_cache,p)==upper_bound(shared_cache,p)==node.bound
        end
        incremental=solve_reuse_irbb(r;variant=:D)
        @assert incremental.result.value==baseline.result.value
        uncached=baseline.oracle.stats.subproblems_solved
        local_work=local_cache.stats.subproblems_solved
        shared_work=shared_cache.stats.subproblems_solved
        @assert uncached>=local_work>=shared_work
        @assert incremental.oracle.stats.subproblems_solved==shared_work
        merge!(row,Dict("status"=>"validated","bb_nodes"=>baseline.result.stats.visited,
            "uncached_computations"=>uncached,"query_local_computations"=>local_work,
            "shared_computations"=>shared_work,"within_query_saved"=>uncached-local_work,
            "across_query_saved"=>local_work-shared_work,
            "shared_key_builds"=>shared_cache.stats.key_builds,
            "incremental_key_builds"=>incremental.oracle.stats.key_builds,
            "incremental_key_savings"=>shared_cache.stats.key_builds-incremental.oracle.stats.key_builds,
            "incremental_reuses"=>incremental.oracle.stats.reused_messages))
        push!(records,row)
        println("attributed ",label,": ",uncached," -> ",local_work," -> ",shared_work);flush(stdout)
    end
    @assert any(get(r,"across_query_saved",0)>0 for r in records)
    output=joinpath(root,"experiments","results","phase3")
    write_records(joinpath(output,"reuse_attribution.csv"),records)
    env=environment_record();env["source_sha256"]=source_hash(root)
    env["config_sha256"]=bytes2hex(DecisionProgrammingAlgorithms.sha256(read(configpath)))
    env["git_commit"]=readchomp(`git -C $root rev-parse HEAD`);env["unix_time"]=time()
    open(io->TOML.print(io,env;sorted=true),joinpath(output,"reuse_environment.toml"),"w")
end

root=normpath(joinpath(@__DIR__,"..","..",".."))
configpath=isempty(ARGS) ? joinpath(root,"experiments","configurations","phase3.toml") : abspath(ARGS[1])
audit_reuse(root,configpath)
