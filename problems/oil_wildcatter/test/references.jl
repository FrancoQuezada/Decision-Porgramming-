if isfile(DecisionProgrammingAlgorithms.paper_oil_path())
@testset "Pinned upstream repeated-seed audit" begin
    include(joinpath(@__DIR__,"..","scripts","OriginalSources.jl"))
    for m in 1:3
        d=OriginalSources.original_data(m,2025)
        @test all(d.S[o,:]==d.S[1,:] for o in 1:3)
        @test all(d.T[i,1,s,:]==d.T[1,1,1,:] for i in 1:m,s in 1:3)
        @test all(d.V[1,i]==d.V[1,1] for i in 1:m)
        x=OriginalSources.as_oil(d); e=OilEvaluator(x)
        @test all(operating_value(e,mask)==operating_value(e,UInt64(0)) for mask in UInt64(0):full_mask(x))
        @test solve_probing(x).policy.tests==0
    end

end
else
    @info "Optional upstream audit/package checks require scripts/setup_external.jl"
end

if all(isfile(joinpath(@__DIR__,"fixtures","prototype_m$(m)_s$(seed).toml"))
       for (m,seed) in ((4,26),(5,25)))
@testset "Supplied synthetic Python pilot inputs independently solved in Julia" begin
    for (m,seed,value,mask) in ((4,26,57.61204042999587,8),(5,25,39.179926121263264,2))
        x=load_oil(joinpath(@__DIR__,"fixtures","prototype_m$(m)_s$(seed).toml"))
        a=enumerate_oil(x).result;b=solve_probing(x)
        @test a.value==b.value
        @test isapprox(Float64(b.value),value;atol=1e-7)
        @test b.policy.tests==mask
        @test validate_probing_bounds(x).nodes==3^m
    end
end
else
    @info "Optional historical pilot snapshots are local research inputs and are not bundled"
end

if isfile(DecisionProgrammingAlgorithms.paper_oil_path())
    include("phase4_paper.jl")
else
    @info "Source-derived Phase 4 tests require scripts/setup_external.jl (existing tests still run)"
end
