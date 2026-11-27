if isfile(DecisionProgrammingAlgorithms.paper_oil_path())
@testset "Pinned upstream source audit and independent package formulations" begin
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
    for m in 1:2,seed in (11,26)
        x=generate_oil(m,seed)
        target=solve_probing(x).value
        for method in (:DP,:RJT)
            r=OriginalSources.package_solve(x,method)
            @test r.status==MOI.OPTIMAL
            @test r.policy_value==target
            @test abs(r.value-Float64(target))<=r.utility_rounding_bound+1e-7
        end
    end
    @test OriginalSources.original_rdp(OriginalSources.original_data(1,2025)).status==MOI.OPTIMAL
    # Agreement on degenerate upstream inputs must not mask source defects.
    informative=generate_oil(1,26)
    defective=OriginalSources.original_rdp(OriginalSources.original_layout(informative))
    @test !isapprox(defective.value,Float64(solve_probing(informative).value);atol=1e-7)
end
else
    @info "Optional upstream audit/package checks require scripts/setup_external.jl"
end

if all(isfile(joinpath(@__DIR__,"fixtures","prototype_m$(m)_s$(seed).toml"))
       for (m,seed) in ((4,26),(5,25)))
@testset "Supplied synthetic Python pilot inputs independently solved in Julia" begin
    for (m,seed,value,mask) in ((4,26,57.61204042999587,8),(5,25,39.179926121263264,2))
        x=load_oil(joinpath(@__DIR__,"fixtures","prototype_m$(m)_s$(seed).toml"))
        a=enumerate_oil(x).result;b=solve_probing(x);c=solve_rdp(x)
        @test a.value==b.value==c.policy_value
        @test isapprox(Float64(b.value),value;atol=1e-7)
        @test isapprox(c.value,value;atol=1e-7)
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
