module Phase3Experiments
using DecisionProgrammingAlgorithms,Random,TOML
const DPA=DecisionProgrammingAlgorithms

function cases(cfg)
    specs=NamedTuple[]
    for stages in cfg["small_stages"],seed in cfg["seeds"],pattern in cfg["patterns"]
        push!(specs,(stages=stages,seed=seed,pattern=Symbol(pattern),information=:state))
    end
    for seed in cfg["seeds"]
        push!(specs,(stages=2,seed=seed,pattern=:noisy,information=:state))
        for information in (:none,:all_past)
            push!(specs,(stages=3,seed=seed,pattern=:open_loop,information=information))
        end
    end
    push!(specs,(stages=3,seed=7,pattern=:observed,information=:state))
    for stages in cfg["large_stages"],seed in cfg["seeds"]
        push!(specs,(stages=stages,seed=seed,pattern=:remember_action,information=:state))
    end
    push!(specs,(stages=3,seed=7,pattern=:noisy,information=:state))
    specs
end

policy_count(id)=prod((big(id.nodes[k[1]].states) for k in policy_keys(id));init=big(1))

function partials(id,cfg,seed)
    ks=policy_keys(id)
    if length(ks)<=cfg["max_exhaustive_partial_rows"]
        ps=PartialPolicy[]
        for code in Iterators.product((0:id.nodes[k[1]].states for k in ks)...)
            push!(ps,PartialPolicy(Dict(ks[i]=>a for (i,a) in enumerate(code) if a!=0)))
        end
        return ps,:exhaustive
    end
    rng=Xoshiro(cfg["validation_seed"]+seed+length(ks))
    ps=PartialPolicy[]
    for t in 1:cfg["sampled_partial_policies"]
        actions=Dict(k=>rand(rng,1:id.nodes[k[1]].states) for k in ks)
        free=randperm(rng,length(ks))[1:mod(t,4)]
        for j in free;delete!(actions,ks[j]);end
        push!(ps,PartialPolicy(actions))
    end
    ps,:sampled
end

function validate_case(r,cfg,seed,checksum,label)
    ps,coverage=partials(r.original,cfg,seed)
    b=StructuredOracle(r);c=cached_oracle(r);d=incremental_oracle(r)
    records=Dict{String,Any}[];parent=nothing
    for p in ps
        a=upper_bound(r,p)
        vb=upper_bound(b,p);vc=upper_bound(c,p)
        vd=evaluate_bound!(d,p;parent);parent=vd.snapshot
        optimum=enumerate_policies(r.original,p).value
        @assert a==vb==vc==vd.value && a>=optimum
        push!(records,Dict("instance_sha256"=>checksum,"case"=>label,"coverage"=>string(coverage),
            "fixings"=>join((get(p.actions,k,0) for k in policy_keys(r.original)),":"),
            "node_optimum_exact"=>string(optimum),"bound_A_exact"=>string(a),
            "bound_B_exact"=>string(vb),"bound_C_exact"=>string(vc),"bound_D_exact"=>string(vd.value),
            "slack"=>Float64(a-optimum)))
    end
    (records=records,coverage=coverage,nodes=length(ps))
end

function run_variant(r,variant)
    if variant==:A
        return (result=solve_irbb(r),oracle=nothing,root_bound=nothing,final_snapshot=nothing,
            peak_snapshot_messages=0,inherited_prunes=0)
    end
    solve_reuse_irbb(r;variant)
end

function metrics(out,variant)
    result=out.result
    row=Dict{String,Any}("objective_exact"=>string(result.value),"objective"=>Float64(result.value),
        "lower_bound_exact"=>string(result.lower_bound),"upper_bound_exact"=>string(result.upper_bound),
        "absolute_gap"=>Float64(absolute_gap(result)),"status"=>string(result.status),
        "bb_nodes"=>result.stats.visited,"pruned"=>result.stats.pruned,
        "bound_time"=>result.stats.bound_time,"policy_evaluation_time"=>result.stats.evaluation_time,
        "incumbent_policy_evaluations"=>result.stats.evaluations,
        "inherited_prunes"=>out.inherited_prunes)
    if variant==:A
        row["full_policy_evaluations"]=result.stats.bound_policy_evaluations
        return row
    end
    o=out.oracle;s=o.stats
    merge!(row,Dict("supported_structured"=>o.plan.support.supported,"oracle_calls"=>s.oracle_calls,
        "fallback_calls"=>s.fallback_calls,"full_policy_evaluations"=>s.full_policy_evaluations,
        "subproblems_solved"=>s.subproblems_solved,"decision_messages_solved"=>s.decision_messages,
        "chance_messages_solved"=>s.chance_messages,"cache_hits"=>s.cache_hits,"cache_misses"=>s.cache_misses,
        "key_builds"=>s.key_builds,"key_time"=>s.key_time,"recurrence_time"=>s.compute_time,
        "reused_messages"=>s.reused_messages,"invalidated_messages"=>s.invalidated_messages,
        "recomputed_messages"=>s.recomputed_messages,"invalidation_time"=>s.invalidation_time,
        "max_snapshot_messages"=>out.peak_snapshot_messages,
        "final_snapshot_memory_bytes"=>isnothing(out.final_snapshot) ? 0 : Base.summarysize(out.final_snapshot)))
    if variant!=:B
        cache=variant==:C ? o.reuse.cache : o.reuse.memo.cache
        cm=cache_metrics(cache)
        merge!(row,Dict("unique_subproblem_keys"=>cm.unique_keys,"cache_entries"=>cm.entries,
            "max_cache_entries"=>cm.peak_entries,"cache_hit_ratio"=>cm.hit_ratio,
            "cache_memory_bytes"=>cm.memory_bytes,"cache_entry_memory_bytes"=>cm.entry_memory_bytes))
    end
    row
end

function run(root,configpath)
    cfg=TOML.parsefile(configpath)
    cfg["repetitions"]>=3 || error("repeated measurements required")
    cfg["warmup_per_case_and_variant"] || error("warmup required")
    cfg["inherited_pruning"] && error("inherited pruning must be off for this comparison")
    output=joinpath(root,"experiments","results","phase3");mkpath(output)
    records=Dict{String,Any}[];bounds=Dict{String,Any}[];skips=Dict{String,Any}[];roots=Dict{String,Any}[]
    for spec in cases(cfg)
        id=generate_maintenance_chain(spec.stages,spec.seed;information=spec.pattern)
        r=chain_relaxation(id;information=spec.information)
        checksum=diagram_hash(id)
        label="d$(spec.stages)_s$(spec.seed)_$(spec.pattern)_$(spec.information)"
        path=joinpath(root,"experiments","instances","phase3","d$(spec.stages)_s$(spec.seed)_$(spec.pattern).toml")
        save_diagram(path,id;metadata=Dict("generator"=>"maintenance-chain-v1",
            "stages"=>spec.stages,"seed"=>spec.seed,"information"=>string(spec.pattern),"repeated"=>true))
        @assert diagram_hash(load_diagram(path))==checksum
        original=enumerate_policies(id)
        reference_count=policy_count(r.relaxed)
        root_bound=upper_bound(StructuredOracle(r))
        @assert root_bound>=original.value
        @assert root_bound==upper_bound(cached_oracle(r))==upper_bound(incremental_oracle(r))
        root_reference=reference_count<=cfg["max_root_reference_policies"]
        root_reference && @assert root_bound==upper_bound(r,PartialPolicy())
        audit=validate_case(r,cfg,spec.seed,checksum,label)
        append!(bounds,audit.records)
        push!(roots,Dict("case"=>label,"instance_sha256"=>checksum,"stages"=>spec.stages,
            "seed"=>spec.seed,"pattern"=>string(spec.pattern),"relaxation"=>string(spec.information),
            "original_policy_count"=>string(policy_count(id)),"relaxed_policy_count"=>string(reference_count),
            "optimum_exact"=>string(original.value),"root_bound_exact"=>string(root_bound),
            "root_slack"=>Float64(root_bound-original.value),"root_reference_checked"=>root_reference,
            "partial_coverage"=>string(audit.coverage),"partial_nodes_checked"=>audit.nodes))
        variants=reference_count<=cfg["max_timed_reference_policies"] ? (:A,:B,:C,:D) : (:B,:C,:D)
        if !(:A in variants)
            push!(skips,Dict("case"=>label,"variant"=>"A","reason"=>"timed_reference_policy_count_guard",
                "relaxed_policy_count"=>string(reference_count),"limit"=>cfg["max_timed_reference_policies"]))
        end
        # Full per-case warmup follows the identical search, including every
        # fixing/key shape subsequently encountered in measured repetitions.
        expected_nodes=nothing;expected_pruned=nothing
        for variant in variants
            warm=run_variant(r,variant)
            @assert warm.result.value==original.value==evaluate_policy(id,warm.result.policy)
            isnothing(expected_nodes) && (expected_nodes=warm.result.stats.visited;expected_pruned=warm.result.stats.pruned)
            @assert warm.result.stats.visited==expected_nodes && warm.result.stats.pruned==expected_pruned
        end
        warm=nothing
        # Rotate method order across repetitions; each solve starts with a fresh cache.
        for rep in 1:cfg["repetitions"]
            ordered=circshift(collect(variants),mod(rep-1,length(variants)))
            for variant in ordered
                GC.gc()
                timed=@timed run_variant(r,variant)
                out=timed.value
                @assert out.result.value==original.value==evaluate_policy(id,out.result.policy)
                @assert out.result.stats.visited==expected_nodes && out.result.stats.pruned==expected_pruned
                row=metrics(out,variant)
                merge!(row,Dict("case"=>label,"stages"=>spec.stages,"seed"=>spec.seed,
                    "pattern"=>string(spec.pattern),"relaxation"=>string(spec.information),
                    "instance"=>relpath(path,root),"instance_sha256"=>checksum,"variant"=>string(variant),
                    "repetition"=>rep,"root_bound_exact"=>string(root_bound),
                    "root_slack"=>Float64(root_bound-original.value),"total_time"=>timed.time,
                    "allocated_bytes"=>timed.bytes,"gc_time"=>timed.gctime))
                push!(records,row)
                out=nothing;timed=nothing
            end
        end
        println("validated ",label,"; policies=",reference_count,"; partial nodes=",audit.nodes,
            "; BB nodes=",expected_nodes);flush(stdout)
    end
    write_records(joinpath(output,"benchmarks.csv"),records)
    write_records(joinpath(output,"bound_validation.csv"),bounds)
    write_records(joinpath(output,"root_bounds.csv"),roots)
    isempty(skips) || write_records(joinpath(output,"skipped_variants.csv"),skips)
    env=environment_record()
    env["source_sha256"]=source_hash(root)
    env["git_commit"]=readchomp(`git -C $root rev-parse HEAD`)
    env["manifest_sha256"]=bytes2hex(DPA.sha256(read(joinpath(root,"Manifest.toml"))))
    env["config_sha256"]=bytes2hex(DPA.sha256(read(configpath)))
    env["unix_time"]=time();env["cases"]=length(roots);env["measurements"]=length(records)
    open(io->TOML.print(io,env;sorted=true),joinpath(output,"environment.toml"),"w")
    println("Saved ",length(records)," measured runs and ",length(bounds)," exact four-oracle comparisons.")
end
end
