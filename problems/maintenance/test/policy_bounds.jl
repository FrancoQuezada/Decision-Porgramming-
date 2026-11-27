@testset "Non-probing partial policies, causal bounds and exact inference" begin
    for seed in 0:9
        id=maintenance_instance(;seed)
        relaxation=InformationRelaxation(id,Dict(3=>[2]))
        enum=enumerate_policies(id)
        bb=solve_irbb(relaxation)
        @test enum.evaluations==8
        @test bb.value==enum.value==evaluate_policy(id,bb.policy)
        @test validate_policy_bounds(relaxation).nodes==27
        @test upper_bound(relaxation,PartialPolicy())>=enum.value
        for z in let zs=Policy[]; foreach_policy(z -> push!(zs,z),id); zs end
            @test evaluate_policy(id,z)==evaluate_policy(id,z,VariableEliminationEvaluator([1,2,3]))
            @test evaluate_policy(id,z)==evaluate_policy(id,z,VariableEliminationEvaluator([3,2,1]))
            # Every complete original policy embeds with the same value.
            lifted=lift_fixings(relaxation,PartialPolicy(z.actions))
            @test enumerate_policies(relaxation.relaxed,lifted).value==evaluate_policy(id,z)
        end
        p=PartialPolicy(Dict((3,(1,))=>2))
        lifted=lift_fixings(relaxation,p)
        @test lifted.actions[(3,(1,1))]==2
        @test lifted.actions[(3,(1,2))]==2
        @test_throws ArgumentError InformationRelaxation(id,Dict(1=>[2]))
        @test_throws ArgumentError InformationRelaxation(id,Dict(2=>[1]))
        @test_throws ArgumentError enumerate_policies(id,PartialPolicy(Dict((3,(9,))=>1)))
        @test_throws ArgumentError evaluate_policy(id,Policy(Dict((1,())=>1)))
        @test_throws ArgumentError evaluate_policy(id,bb.policy,VariableEliminationEvaluator([1,1,3]))
        modified=maintenance_instance(;seed=100+seed)
        if modified.nodes[2].kernel!=id.nodes[2].kernel
            @test_throws ArgumentError InformationRelaxation(id,modified)
        end
    end
end
