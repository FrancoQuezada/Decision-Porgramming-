@testset "Enumeration = probing IRBB = RDP on identical instances" begin
    for m in 0:4,seed in (1,11,26),kind in (:informative,:uninformative,:heterogeneous,:redundant)
        x=generate_oil(m,seed;kind)
        enumeration=enumerate_oil(x)
        bb=solve_probing(x)
        milp=solve_rdp(x)
        @test bb.status==:optimal_exact
        @test bb.value==enumeration.result.value==evaluate_policy(x,bb.policy)
        @test bb.upper_bound==bb.lower_bound
        @test milp.status==MOI.OPTIMAL
        @test isapprox(milp.value,Float64(bb.value);atol=1e-7,rtol=1e-9)
        @test isapprox(milp.value,Float64(milp.policy_value);atol=1e-7,rtol=1e-9)
        @test milp.policy_value==bb.value
        audit=validate_probing_bounds(x)
        @test audit.nodes==3^m
        e=OilEvaluator(x)
        for (mask,v) in enumeration.values
            @test portfolio_value(e,mask)==v
            @test evaluate_policy(x,optimal_oil_policy(e,mask))==v
        end
        if kind==:uninformative
            @test bb.policy.tests==0
            @test all(operating_value(e,mask)==operating_value(e,UInt64(0)) for mask in keys(enumeration.values))
        elseif kind==:redundant && m>1
            @test operating_value(e,UInt64(1))==operating_value(e,full_mask(x))
        end
    end
    for seed in (25,26)
        x=generate_oil(5,seed)
        @test enumerate_oil(x).result.value==solve_probing(x).value
        @test isapprox(solve_rdp(x).value,Float64(solve_probing(x).value);atol=1e-7)
        @test validate_probing_bounds(x).nodes==243
    end
end

@testset "All drilling policies, degenerate probabilities, cost and utility cases" begin
    for m in 0:2,seed in 1:3
        x=generate_oil(m,seed;states=2)
        e=OilEvaluator(x)
        for mask in UInt64(0):full_mask(x)
            histories=collect(DecisionProgrammingAlgorithms.outcomes(2,count_ones(mask)))[:]
            best=maximum(evaluate_policy(x,OilPolicy(mask,Dict(histories[k]=>actions[k] for k in eachindex(histories))))
                for actions in Iterators.product(ntuple(_ -> (false,true),length(histories))...))
            @test best==portfolio_value(e,mask)
        end
    end
    for costs in ([0,0],[0,1000],[1000,1000]), payoff in ([-1,-2],[-100,150])
        reports=zeros(2,2,2)
        reports[:,1,1].=1; reports[:,2,2].=1
        x=OilInstance([0.5,0.5],[1 0;0 1],reports,payoff,costs)
        a=solve_probing(x)
        @test a.value==enumerate_oil(x).result.value
        @test isapprox(solve_rdp(x).value,Float64(a.value);atol=1e-7)
        @test validate_probing_bounds(x).nodes==9
    end
    reports=zeros(1,2,3); reports[1,1,:]=[1-1e-14,1e-14,0];reports[1,2,:]=[0,1,0]
    x=OilInstance([0,1],[1 0;0 1],reports,[-100,100],[0])
    @test solve_probing(x).value==100
    @test solve_rdp(x).policy_value==100
    x=generate_oil(2,8;states=4,report_states=2,accuracy=[0.4,0.95])
    @test solve_probing(x).value==enumerate_oil(x).result.value==solve_rdp(x).policy_value
end
