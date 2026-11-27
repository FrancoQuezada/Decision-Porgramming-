"""Runtime access to pinned upstream sources. No upstream code is redistributed here."""
module OriginalSources
using Random
using DecisionProgrammingAlgorithms

const ROOT=normpath(joinpath(@__DIR__,"..","..",".."))
const REF=joinpath(ROOT,"external","Decision-Programming-new-formulation")
const EXPECTED="47d4a32716e9642fb1a04d67cce48204446d597b"

function verify_reference()
    readchomp(`git -C $REF rev-parse HEAD`)==EXPECTED || error("unexpected upstream commit")
    isempty(readchomp(`git -C $REF status --porcelain`)) || error("modified upstream reference")
end

function source_tree(name)
    verify_reference()
    Meta.parseall(read(joinpath(REF,"oil",name),String))
end

function original_data(m::Int,seed::Int)
    # Select the exact source expressions from O=zeros(...) through scaler=...
    # inside the p loop. No hand-written reconstruction of its RNG calls.
    tree=source_tree("test_oil_DP.jl")
    outer=only(x for x in tree.args if x isa Expr && x.head==:for)
    inner=only(x for x in outer.args[2].args if x isa Expr && x.head==:for)
    statements=inner.args[2].args
    assignment_to(x,name)=x isa Expr && x.head==:(=) && x.args[1]==name
    first=findfirst(x -> assignment_to(x,:O),statements)
    last=findfirst(x -> assignment_to(x,:scaler),statements)
    body=Expr(:block,statements[first:last]...,
        :((O=O,S=S,T=T,V=V,U=U,scaler=scaler,seed=seed,tests=No_tests)))
    # The isolated closure has only the original loop's required local inputs.
    f=Core.eval(@__MODULE__, :(function (No_tests, seed)
        No_states=3
        $body
    end))
    Base.invokelatest(f,m,seed)
end

function as_oil(d)
    OilInstance(d.O,d.S,d.T[:,1,:,2:end],d.U[:,1],-d.V[1,:];
        metadata=Dict("generator"=>"upstream-extracted", "seed"=>d.seed,
            "kind"=>"original", "source_commit"=>EXPECTED))
end

end
