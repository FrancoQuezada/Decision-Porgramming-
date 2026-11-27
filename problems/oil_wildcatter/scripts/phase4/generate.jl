using DecisionProgrammingAlgorithms, TOML, DelimitedFiles, Random, SHA
include(joinpath(@__DIR__,"..","OriginalSources.jl"))
const ROOT=normpath(joinpath(@__DIR__,"..","..","..",".."))
const DEST=joinpath(ROOT,"experiments","phase4")
mkpath(joinpath(DEST,"instances"));mkpath(joinpath(DEST,"original_raw"))
records=Dict{String,Any}[]
function store(x,id,campaign,profile,seed,m,index;raw=nothing)
    path=joinpath(DEST,"instances",id*".toml");save_oil(path,x)
    informative=all(length(unique(eachrow(x.geology*x.reports[i,:,:])))>1 for i in 1:m)
    r=Dict{String,Any}("id"=>id,"campaign"=>campaign,"profile"=>profile,"seed"=>seed,
        "seed_index"=>index,"tests"=>m,"states"=>size(x.geology,2),"reports"=>size(x.reports,3),
        "instance_hash"=>instance_hash(x),"instance"=>relpath(path,ROOT),"statistically_informative"=>informative)
    if raw!==nothing
        payload=Dict{String,Any}("format"=>"upstream-float64-bits-v1","seed"=>seed,"tests"=>m,
            "source_commit"=>OriginalSources.EXPECTED,"scaler"=>raw.scaler)
        for key in (:O,:S,:T,:V,:U)
            a=getproperty(raw,key)
            payload[string(key)]=Dict("size"=>collect(size(a)),"column_major_uint64_hex"=>string.(reinterpret(UInt64,vec(a));base=16,pad=16))
        end
        rawpath=joinpath(DEST,"original_raw",id*".toml")
        open(io->TOML.print(io,payload;sorted=true),rawpath,"w")
        r["raw_snapshot"]=relpath(rawpath,ROOT)
        r["raw_hash"]=bytes2hex(sha256(read(rawpath)))
        layout=paper_layout(x)
        r["max_float_normalization_change"]=maximum(maximum(abs.(getproperty(layout,k).-getproperty(raw,k))) for k in (:O,:S,:T,:V,:U))
        r["identical_geology_rows"]=all(raw.S[o,:]==raw.S[1,:] for o in axes(raw.S,1))
        r["identical_test_rows"]=all(raw.T[i,1,s,:]==raw.T[1,1,1,:] for i in 1:m,s in axes(raw.S,2))
        r["identical_test_costs"]=all(==(first(x.costs)),x.costs)
    end
    push!(records,r)
end
for m in 1:8
    seeds=vec(readdlm(joinpath(OriginalSources.REF,"Results","oil","seeds_$m.csv"),','))
    @assert length(seeds)==50
    for (j,seed0) in enumerate(seeds)
        seed=Int(seed0);raw=OriginalSources.original_data(m,seed)
        store(OriginalSources.as_oil(raw),"A_m$(m)_i$(lpad(j,2,'0'))","A","original",seed,m,j;raw)
    end
end
for (j,seed) in enumerate((7,19,29,41,53)),m in 1:8,profile in ("standard","expensive","accurate","two_state","four_state")
    rng=Xoshiro(seed+10000+m)
    options=profile=="standard" ? (;accuracy=.8) :
        profile=="expensive" ? (;accuracy=.35,costs=15 .+20rand(rng,m)) :
        profile=="accurate" ? (;accuracy=.95,costs=.5 .+3rand(rng,m),drilling_cost=130.,rewards=[0.,100.,400.]) :
        profile=="two_state" ? (;states=2,report_states=2,accuracy=.75,drilling_cost=80.,rewards=[0.,200.]) :
        (;states=4,report_states=4,accuracy=.7,costs=3 .+12rand(rng,m),drilling_cost=100.,rewards=[0.,80.,160.,360.])
    x=generate_oil(m,seed;options...)
    store(x,"B_$(profile)_m$(m)_s$(seed)","B",profile,seed,m,j)
end
# The two-state profile permits an inexpensive extension beyond the paper range.
for (j,seed) in enumerate((7,19,29,41,53)),m in 9:10
    x=generate_oil(m,seed;states=2,report_states=2,accuracy=.75,drilling_cost=80.,rewards=[0.,200.])
    store(x,"B_two_state_m$(m)_s$(seed)","B","two_state",seed,m,j)
end
write_records(joinpath(DEST,"cases.csv"),records)
open(io->TOML.print(io,Dict("environment"=>environment_record(),"source_hash"=>source_hash(ROOT),
    "cases"=>length(records),"note"=>"Generated once; all algorithms reload canonical exact snapshots. Raw upstream Float64 bits archived separately.");sorted=true),joinpath(DEST,"generation.toml"),"w")
println("Saved ",length(records)," instances")
