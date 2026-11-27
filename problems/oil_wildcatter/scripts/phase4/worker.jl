# Persistent single-threaded worker. Input: tab-separated job fields; output events
# delimit the measured interval for the parent process's wall/RSS watchdog.
using DecisionProgrammingAlgorithms,TOML,SHA,JuMP
import MathOptInterface as MOI
include("CPLEXConfig.jl")
const ROOT=normpath(joinpath(@__DIR__,"..","..","..",".."))
const ENV_HASH=bytes2hex(sha256(read(joinpath(ROOT,"environments","cplex","Manifest.toml"))))
const CODE_HASH=source_hash(ROOT)
const CODE_COMMIT=readchomp(`git -C $ROOT rev-parse HEAD`)
function solve(algorithm,x,seconds)
    algorithm=="irbb" && return solve_probing(x)
    algorithm=="enumeration" && return enumerate_oil(x).result
    algorithm=="independent" && return solve_rdp(x;optimizer=CPLEXConfig.optimizer(time_limit=seconds),time_limit=seconds)
    solve_paper_rdp(x;version=Symbol(algorithm),optimizer=CPLEXConfig.optimizer(time_limit=seconds),time_limit=seconds)
end
function policy_payload(p)
    Dict("test_mask"=>string(p.tests),"selected_tests"=>selected_tests_dummy(p),
        "drilling_rule"=>[Dict("reports"=>collect(k),"drill"=>v) for (k,v) in sort(collect(p.drill);by=first)])
end
selected_tests_dummy(p)=[i for i in 1:60 if p.tests & (UInt64(1)<<(i-1))!=0]
function put!(d,k,v)
    v===nothing && return
    v isa AbstractFloat && !isfinite(v) && return
    d[k]=v isa Symbol || v isa MOI.TerminationStatusCode || v isa MOI.ResultStatusCode ? string(v) : v
end
function execute(algorithm,x,seconds)
    measured=@timed solve(algorithm,x,seconds)
    r=measured.value
    row=Dict{String,Any}("algorithm"=>algorithm,"elapsed"=>measured.time,
        "allocated_bytes"=>measured.bytes,"gc_time"=>measured.gctime,
        "compilation_time"=>measured.compile_time,"recompilation_time"=>measured.recompile_time,
        "code_hash"=>CODE_HASH,"code_commit"=>CODE_COMMIT,"environment_hash"=>ENV_HASH,"instance_hash"=>instance_hash(x),
        "julia_threads"=>Threads.nthreads(),"solver_threads"=>1)
    if algorithm in ("original","corrected")
        for k in (:status,:primal_status,:raw_status,:nominal_value,:nominal_lower_bound,:nominal_upper_bound,
                :preprocessing_time,:build_time,:source_total_time,:attach_time,:solve_time,:nodes,
                :variables,:constraints,:shift,:policy_decoding_time,:solver,:solver_version)
            put!(row,string(k),getproperty(r,k))
        end
        for k in (:raw_invalid_test_rows,:raw_invalid_drilling_rows,:missing_reachable_rows,:invalid_reachable_rows)
            put!(row,string(k),getproperty(r.policy_diagnostics,k))
        end
        row["bound_scope"]=algorithm=="original" ? "defective_source_model" : "physical_float64_model"
        put!(row,"lower_bound",r.nominal_lower_bound);put!(row,"upper_bound",r.nominal_upper_bound)
        put!(row,"value",r.nominal_value)
    elseif algorithm=="independent"
        for k in (:status,:lower_bound,:upper_bound,:value,:shift,:preprocessing_time,:build_time,:solve_time,
                :solver_time,:variables,:constraints,:solver,:solver_version)
            put!(row,string(k),getproperty(r,k))
        end
        row["bound_scope"]="physical_float64_model"
    else
        row["status"]=string(r.status);row["value"]=Float64(r.value);row["value_exact"]=string(r.value)
        row["lower_bound"]=Float64(r.lower_bound);row["upper_bound"]=Float64(r.upper_bound)
        row["bound_scope"]="physical_exact_rational"
        for k in (:visited,:pruned,:expanded,:evaluations,:cache_hits,:evaluation_time,:bound_time)
            row[string(k)]=getproperty(r.stats,k)
        end
        row["cache_misses"]=r.stats.evaluations
    end
    if haskey(row,"lower_bound") && haskey(row,"upper_bound")
        row["absolute_gap"]=max(0.,row["upper_bound"]-row["lower_bound"])
        row["relative_gap"]=row["absolute_gap"]/max(1.,abs(row["lower_bound"]))
    end
    if r.policy!==nothing
        t=time_ns();v=evaluate_policy(x,r.policy)
        row["validation_time"]=(time_ns()-t)/1e9
        row["policy_value"]=Float64(v);row["policy_value_exact"]=string(v)
        row["policy_complete"]=true
        row["objective_policy_consistent"]=isapprox(row["value"],Float64(v);atol=1e-7,rtol=1e-9)
        row["policy"]=policy_payload(r.policy)
    else
        row["policy_complete"]=false;row["objective_policy_consistent"]=false
    end
    row
end
# All algorithm entry points are compiled on a tiny instance, outside measurements.
x=generate_oil(1,999)
for alg in ("original","corrected","irbb","independent","enumeration")
    solve(alg,x,5.)
end
# A worker may restart after a hard timeout. Compile report-tuple and dense-array
# arities on a cheap one-state/one-report input before announcing START. These
# shapes have the same Julia types as the measured input; values are irrelevant
# to specialization. No measured algorithm or original input is changed.
const TYPE_WARMED=Set{Tuple{String,Int}}()
function warm_types(algorithm,m)
    key=(algorithm,m)
    key in TYPE_WARMED && return 0.0
    started=time_ns()
    sizes=algorithm in ("irbb","enumeration") ? (1:m) : (m:m)
    for k in sizes
        cheap=OilInstance([1.],ones(1,1),ones(k,1,1),[1.],ones(k))
        solve(algorithm,cheap,5.)
        push!(TYPE_WARMED,(algorithm,k))
    end
    (time_ns()-started)/1e9
end
println("READY");flush(stdout)
for line in eachline(stdin)
    fields=split(line,'\t');length(fields)==6 || error("invalid worker command")
    id,algorithm,path,seconds0,output,role=fields;seconds=parse(Float64,seconds0)
    x=load_oil(joinpath(ROOT,path));type_warmup=warm_types(algorithm,ntests(x));GC.gc()
    println("START\t",id);flush(stdout)
    result=try execute(algorithm,x,seconds) catch e
        Dict{String,Any}("algorithm"=>algorithm,"status"=>"ERROR","error"=>sprint(showerror,e,catch_backtrace()),
            "instance_hash"=>instance_hash(x),"code_hash"=>CODE_HASH,"code_commit"=>CODE_COMMIT,"environment_hash"=>ENV_HASH)
    end
    println("END\t",id);flush(stdout)
    result["run_id"]=id;result["role"]=role;result["type_warmup_time"]=type_warmup
    mkpath(dirname(output));tmp=output*".tmp"
    open(io->TOML.print(io,result;sorted=true),tmp,"w");mv(tmp,output;force=true)
    println("DONE\t",id);flush(stdout)
end
