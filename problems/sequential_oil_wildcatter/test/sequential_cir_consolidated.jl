using Test, DecisionProgrammingAlgorithms, Random
const CIR_DPA=DecisionProgrammingAlgorithms

function cir_prefix_witness(;costs=[1//10,10],deterministic=true)
    reports=zeros(Exact,2,2,2)
    for i in 1:2
        reports[i,:,:]=deterministic ? [1 0;0 1] : [3//4 1//4;1//4 3//4]
    end
    OilInstance([1//2,1//2],[1 0;0 1],reports,[-1,1],costs)
end

@testset "Two-message updates, exact cache equality and rollback" begin
    rng=Xoshiro(92)
    for x in (cir_prefix_witness(),cir_prefix_witness(deterministic=false),generate_oil(3,71;states=2)),
            mode in (:reference,:incremental,:cached),collisions in (false,true)
        s=SequentialCIRState(x;message_count=2,mode,force_cache_collisions=collisions)
        @test eltype(s.messages)==NTuple{2,Exact}
        @test s.semantics==:cir_ul_v1
        rows=sequential_policy_rows(x)
        for _ in 1:15
            checkpoint=cir_checkpoint(s)
            changes=Dict(key=>rand(rng,(false,true)) for key in rand(rng,rows,3))
            cir_update!(s,changes)
            ref=sequential_cir_reference(x,PartialSequentialOilPolicy(changes))
            @test all(s.messages[j]==ref.messages[s.keys[j]][1:2] for j in eachindex(s.keys))
            cir_rollback!(s,checkpoint)
            ref=sequential_cir_reference(x)
            @test all(s.messages[j]==ref.messages[s.keys[j]][1:2] for j in eachindex(s.keys))
        end
        cir_update!(s,Dict(rows[end]=>true)); cir_rollback!(s,0)
        before=s.stats.cache_hits; cir_update!(s,Dict(rows[end]=>true))
        mode==:cached && @test s.stats.cache_hits>before
    end
    @test_throws ArgumentError SequentialCIRState(cir_prefix_witness();message_count=2,semantics=:cir_v1)
end

@testset "Consolidated search: exact objectives and full visit trace equivalence" begin
    cases=[cir_prefix_witness(),cir_prefix_witness(deterministic=false),
        cir_prefix_witness(costs=[0,0]),cir_prefix_witness(costs=[100,100]),
        generate_oil(0,1;states=2),generate_oil(3,71;states=2),generate_oil(3,79;states=2,costs=[0,0,0])]
    for x in cases
        traces=String[]; results=[]
        for (variant,bound) in ((:combined_cir,:full_information),(:combined_cir,:legacy_nonsequential),(:cir,nothing))
            io=IOBuffer()
            result=solve_sequential_probing(x;variant,bound,max_rows=100,progress_every=1,progress_io=io)
            push!(results,result)
            trace=replace(String(take!(io)),r"variant=\w+"=>"",r" elapsed=[^\n]+"=>"")
            push!(traces,trace)
            @test result.status==:optimal_exact
            @test result.value==solve_sequential_dp(x).value==evaluate_policy(x,result.policy)
        end
        @test all(==(traces[1]),traces)
        for field in (:visited,:expanded,:pruned,:maximum_depth,:incumbent_updates,:root_lower_bound,:root_upper_bound)
            @test all(getfield(r.stats,field)==getfield(results[1].stats,field) for r in results)
        end
        new=results[3]
        @test new.stats.pruned_by_primary_bound==new.stats.pruned_by_cost_bound==0
        @test new.stats.cir.initial_state_time>=0
        no_certificate=solve_sequential_probing(x;variant=:cir,root_certificate=false,max_rows=100)
        @test no_certificate.value==new.value
        @test no_certificate.stats.root_certificates==0
        @test no_certificate.stats.bound_policy_evaluations==0 # No FI portfolio evaluation.
    end
    x=cir_prefix_witness()
    for bound in (:full_information,:legacy_nonsequential)
        @test_throws ArgumentError solve_sequential_probing(x;variant=:cir,bound)
    end
    @test_throws ArgumentError solve_sequential_probing(x;variant=:combined_cir,root_certificate=false)
    @test solve_sequential_probing(x;variant=:combined_cir).value==solve_sequential_dp(x).value
end

function cir_ancestor_closed(x,p)
    q=canonical_sequential_policy(x,p)
    all(haskey(q.actions,(j,h[1:j-1])) for ((i,h),_) in q.actions for j in 1:i-1)
end

function check_cir_dominance(x,p)
    e=OilEvaluator(x); ref=sequential_cir_reference(x,p)
    fi=CIR_DPA.upper_bound(SequentialProbingBound(e,:full_information),p)
    legacy=CIR_DPA.upper_bound(SequentialProbingBound(e,:legacy_nonsequential),p)
    @test ref.upper<=legacy<=fi
    if cir_ancestor_closed(x,p)
        cost=minimum_sequential_testing_cost(x,p)
        q=canonical_sequential_policy(x,p)
        # Every fixed test's reach probability is independent of remaining choices.
        fixedcost=sum((x.costs[i]*sum(x.prior[o]*x.geology[o,s]*
            prod((h[j]==0 ? one(Exact) : x.reports[j,s,h[j]] for j in eachindex(h));init=one(Exact))
            for o in eachindex(x.prior),s in axes(x.geology,2))
            for ((i,h),a) in q.actions if a);init=zero(Exact))
        @test cost==fixedcost
        @test ref.upper<=fi-cost
        @test min(fi,fi-cost,ref.upper)==ref.upper
        @test min(legacy,fi-cost,ref.upper)==ref.upper
    end
end

@testset "CIR dominance: unrestricted counterexample and ancestor-closed theorem" begin
    x=cir_prefix_witness()
    p=PartialSequentialOilPolicy(Dict((2,(0,))=>true,(2,(1,))=>false,(2,(2,))=>false))
    @test !cir_ancestor_closed(x,p)
    ref=sequential_cir_reference(x,p)
    bound=sequential_cost_aware_bound(SequentialProbingBound(OilEvaluator(x),:full_information),p)
    @test ref.upper==1//2>bound.value==2//5
    @test solve_sequential_dp(x,p).value==bound.value
    for x in (cir_prefix_witness(),cir_prefix_witness(deterministic=false),
            cir_prefix_witness(costs=[0,0]),cir_prefix_witness(costs=[10,1//10]))
        rows=sequential_policy_rows(x)
        for assignment in Iterators.product(ntuple(_->(-1,0,1),length(rows))...)
            p=PartialSequentialOilPolicy(Dict(rows[j]=>Bool(assignment[j])
                for j in eachindex(rows) if assignment[j]>=0))
            check_cir_dominance(x,p)
        end
    end
end

@testset "Every unpruned three-stage DFS node is ancestor closed" begin
    for kind in (:informative,:redundant), costs in ([0,0,0],[1//10,5,1])
        x=generate_oil(3,79;states=2,kind,costs)
        nodes=Ref(0)
        function visit(p)
            p=canonical_sequential_policy(x,p); nodes[]+=1
            @test cir_ancestor_closed(x,p)
            check_cir_dominance(x,p)
            reachable=reachable_sequential_rows(x,p)
            k=findfirst(key->!haskey(p.actions,key),reachable)
            isnothing(k) && return
            for a in (false,true)
                visit(PartialSequentialOilPolicy(merge(p.actions,Dict(reachable[k]=>a))))
            end
        end
        visit(PartialSequentialOilPolicy())
        @test nodes[]==83
    end
end
