@testset "Input validation and exact instance persistence" begin
    x=generate_oil(3,26)
    @test instance_hash(x)==instance_hash(generate_oil(3,26))
    @test instance_hash(x)!=instance_hash(generate_oil(3,25))
    @test all(sum(x.geology;dims=2).==1)
    @test all(sum(x.reports;dims=3).==1)
    @test length(unique(x.geology[o,:] for o in axes(x.geology,1)))>1
    for i in 1:ntests(x)
        # Effective report distributions given O, not just conditional on S.
        effective=x.geology*x.reports[i,:,:]
        @test effective[1,:]!=effective[2,:]
    end
    mktempdir() do dir
        file=save_oil(joinpath(dir,"instance.toml"),x)
        @test instance_hash(load_oil(file))==instance_hash(x)
        z=generate_oil(0,1)
        @test instance_hash(load_oil(save_oil(joinpath(dir,"zero.toml"),z)))==instance_hash(z)
    end
    @test_throws ArgumentError OilInstance([0.5,0.5],[1.0 0;0 1.0],ones(1,2,1),[-1,1],[-1])
    @test_throws ArgumentError OilInstance([-0.1,1.1],[1.0 0;0 1.0],ones(1,2,1),[-1,1],[0])
    @test_throws ArgumentError OilInstance([0.4,0.4],[1.0 0;0 1.0],ones(1,2,1),[-1,1],[0])
    @test_throws DimensionMismatch OilInstance([0.5,0.5],ones(2,1),ones(1,2,1),[-1,1],[0])
    @test_throws ArgumentError generate_oil(2,1;accuracy=1.1)
    @test_throws ArgumentError ProbingNode(UInt64(1),UInt64(1))
    @test_throws ArgumentError operating_value(OilEvaluator(x),UInt64(8))
end
