# Source-derived model tests use the existing free solver in the root environment;
# the separate CPLEX integration test/campaign exercises the primary solver.
using HiGHS, JuMP
@testset "Pinned source transformation and minimally corrected RDP" begin
    corrected=derive_paper_model()
    @test corrected.mathematical_fingerprint!=corrected.source_mathematical_fingerprint
    @test corrected.counts==Dict(:report_axis=>1,:coefficient_shape=>1,:drilling_axes=>1,:fixed_coordinates=>6)
    DPA=DecisionProgrammingAlgorithms
    @test collect(DPA.paper_actual_indices([2,1:3,2]))==collect(CartesianIndices((2:2,1:3,2:2)))
    optimizer=optimizer_with_attributes(HiGHS.Optimizer,"threads"=>1,"mip_rel_gap"=>0.,"mip_abs_gap"=>1e-9)
    for m in 1:3,seed in (7,19),nr in (2,3)
        x=generate_oil(m,seed;report_states=nr)
        exact=enumerate_oil(x).result
        r=solve_paper_rdp(x;optimizer,time_limit=30.)
        @test r.status==MOI.OPTIMAL
        @test r.policy!==nothing
        @test evaluate_policy(x,r.policy)==exact.value
        @test isapprox(r.nominal_value,Float64(exact.value);atol=1e-7,rtol=1e-9)
        @test r.variables==paper_model_size(x).variables
        @test r.policy_diagnostics.raw_invalid_drilling_rows==0
    end
    x=generate_oil(1,7)
    @test size(paper_layout(x).T,4)==size(x.reports,3)+1
    @test paper_model_size(x).y==16
    # Non-square state/report dimensions, exact zeros and utility accounting.
    x=generate_oil(2,7;states=4,report_states=2,kind=:redundant,
        costs=[1000.,1000.],drilling_cost=500.,rewards=[0.,100.,200.,300.])
    r=solve_paper_rdp(x;optimizer)
    @test isapprox(r.nominal_value,0.;atol=1e-7)
    @test evaluate_policy(x,r.policy)==0
end
@testset "Corrected RDP matches the unique positive-probability action" begin
    x=OilInstance([1//2,1//2],[1 0;0 1],reshape([1,0,0,1],1,2,2),[-100,100],[1])
    r=solve_rdp(x;optimizer=optimizer_with_attributes(HiGHS.Optimizer,"threads"=>1,"mip_rel_gap"=>0.))
    irbb=solve_probing(x)
    @test r.status==MOI.OPTIMAL
    @test r.policy.tests==irbb.policy.tests==1
    @test r.policy.drill==irbb.policy.drill
    @test evaluate_policy(x,r.policy)==irbb.value
end
