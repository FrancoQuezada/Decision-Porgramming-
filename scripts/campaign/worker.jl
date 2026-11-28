using DecisionProgrammingAlgorithms, JuMP, LinearAlgebra, SHA, TOML
import MathOptInterface as MOI

const MILP_OBJECTIVE_ATOL = 0.1

if length(ARGS) in (7,8) && ARGS[4] in ("rdp","rjt")
    import CPLEX
end

function atomic_toml(path, record)
    temp=path*".tmp"
    open(io->TOML.print(io,record;sorted=true),temp,"w")
    mv(temp,path;force=true)
end

function factory_for(config,seconds)
    values=TOML.parsefile(config)
    parameters=merge(values["common"],values["CPLEX-Default"])
    parameters["CPXPARAM_Threads"]==1 || error("CPLEX must use one thread")
    parameters["CPXPARAM_TimeLimit"]=seconds
    optimizer_with_attributes(CPLEX.Optimizer,collect(pairs(parameters))...),parameters
end

function solve_job(x,problem,method,seconds,factory)
    if method=="cir" && problem=="sequential"
        return solve_sequential_cir(x;max_rows=typemax(Int),time_limit=max(.001,seconds-2.),
            progress_every=10000)
    elseif method=="irbb" && problem=="ex-ante"
        return solve_probing(x;max_tests=20)
    elseif method=="rdp"
        return problem=="ex-ante" ? solve_rdp(x;optimizer=factory,time_limit=seconds) :
            solve_sequential_rdp(x;optimizer=factory,time_limit=seconds,
                total_time_limit=seconds,max_segments=typemax(Int))
    elseif method=="rjt"
        return solve_rjt(x;sequential=problem=="sequential",optimizer=factory,
            time_limit=seconds,total_time_limit=seconds,max_tests=typemax(Int),
            max_policy_rows=typemax(Int))
    end
    error("unsupported problem or method")
end

function record_milp!(row,r)
    row["bound_scope"]="physical_float64_model"
    row["native_termination_status"]=string(r.status)
    row["native_primal_status"]=string(r.primal_status)
    for (key,names) in (
        "nominal_objective"=>(:nominal_value,:value),
        "best_upper_bound"=>(:nominal_upper_bound,:upper_bound),
        "preprocessing_seconds"=>(:preprocessing_time,),
        "construction_seconds"=>(:build_time,),
        "diagram_preprocessing_seconds"=>(:diagram_preprocessing_time,),
        "optimization_seconds"=>(:solve_time,),
        "optimizer_time_limit_seconds"=>(:optimizer_time_limit,),
        "policy_recovery_seconds"=>(:policy_recovery_time,),
        "in_procedure_policy_evaluation_seconds"=>(:in_procedure_policy_evaluation_time,),
        "solver_seconds"=>(:solver_time,:solve_time),
        "milp_nodes"=>(:nodes,), "variables"=>(:variables,), "constraints"=>(:constraints,),
        "solver_version"=>(:solver_version,), "native_mip_gap"=>(:mip_gap,),
        "shift"=>(:shift,), "raw_status"=>(:raw_status,))
        for name in names
            hasproperty(r,name) || continue
            value=getproperty(r,name)
            if value!==nothing && (!(value isa Real) || isfinite(value))
                row[key]=value
                break
            end
        end
    end
end

function record_search!(row,r)
    row["bound_scope"]="physical_exact_rational"
    row["objective_exact"]=string(r.value)
    row["lower_bound_exact"]=string(r.lower_bound)
    row["upper_bound_exact"]=string(r.upper_bound)
    row["best_feasible_objective"]=Float64(r.lower_bound)
    row["best_upper_bound"]=Float64(r.upper_bound)
    row["irbb_nodes"]=r.stats.visited
    for name in fieldnames(typeof(r.stats))
        value=getfield(r.stats,name)
        value===nothing && continue
        row[string(name)]=name==:cir ? Dict(string(k)=>getfield(value,k)
            for k in fieldnames(typeof(value))) : value isa Rational ? string(value) : value
    end
end

function save_policy(path,p)
    record=Dict{String,Any}("drill"=>[Dict("history"=>collect(h),"action"=>a)
        for (h,a) in sort(collect(p.drill);by=first)])
    if p isa OilPolicy
        record["tests"]=string(p.tests)
    else
        record["testing"]=[Dict("stage"=>i,"history"=>collect(h),"action"=>a)
            for ((i,h),a) in sort(collect(p.testing);by=first)]
    end
    atomic_toml(path,record)
end

function worker(args)
    path,sha,problem,method,budget,folder,config=args[1:7]
    reference=length(args)==8 && !isempty(args[8]) ? parse(Exact,args[8]) : nothing
    seconds=parse(Float64,budget)
    Threads.nthreads()==1 || error("one Julia computation thread required")
    BLAS.set_num_threads(1)
    keys=("JULIA_NUM_THREADS","OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
          "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
    all(get(ENV,k,"")=="1" for k in keys) || error("worker thread environment mismatch")
    row=Dict{String,Any}("status"=>"ERROR","feasibility_status"=>"UNAVAILABLE",
        "certified_optimal"=>false,"julia_version"=>string(VERSION),"computation_threads"=>1)
    try
        bytes2hex(sha256(read(path)))==sha || error("instance file checksum changed")
        x=load_oil(path)
        instance_hash(x)==sha || error("physical instance checksum changed")
        row["instance_file_sha256"]=sha
        factory=nothing
        if method in ("rdp","rjt")
            factory,parameters=factory_for(config,seconds)
            row["solver"]="CPLEX"
            row["cplex_jl_version"]=string(pkgversion(CPLEX))
            row["cplex_parameters"]=parameters
        end
        warm=method=="cir" ? generate_oil(2,71;states=2,costs=[0,0]) :
            OilInstance([1.],ones(1,1),ones(1,1,1),[1.],ones(1))
        start=time_ns()
        solve_job(warm,problem,method,30.,factory)
        row["warmup_seconds"]=(time_ns()-start)/1e9
        GC.gc()
        atomic_toml(joinpath(folder,"started.toml"),Dict("monotonic_seconds"=>time_ns()/1e9,
            "warmup_seconds"=>row["warmup_seconds"]))
        timed=@timed solve_job(x,problem,method,seconds,factory)
        r=timed.value
        row["elapsed"]=timed.time
        row["allocated_bytes"]=timed.bytes
        row["compilation_seconds"]=timed.compile_time
        row["recompilation_seconds"]=timed.recompile_time
        row["gc_seconds"]=timed.gctime
        exact=r isa SearchResult
        row["status"]=r.status===:optimal_exact ? "OPTIMAL" : uppercase(string(r.status))
        row["termination_reason"]=string(r.status)
        exact ? record_search!(row,r) : record_milp!(row,r)
        if reference!==nothing
            row["reference_exact"]=string(reference)
        end
        atomic_toml(joinpath(folder,"solved.toml"),row)
        if r.policy!==nothing
            validation=time_ns()
            value=evaluate_policy(x,r.policy)
            objective=exact ? r.value : get(row,"nominal_objective",nothing)
            agrees=exact ? value==objective :
                objective!==nothing && isapprox(Float64(value),objective;atol=MILP_OBJECTIVE_ATOL,rtol=0.0)
            if !exact && objective!==nothing
                row["objective_absolute_tolerance"]=MILP_OBJECTIVE_ATOL
                row["objective_policy_absolute_difference"]=abs(Float64(value)-objective)
            end
            # For the planned large CIR sizes, external policy certification
            # does not launch a second, potentially unbounded exact search.
            if reference===nothing && !exact && problem=="sequential" && row["status"]=="OPTIMAL"
                reference=solve_sequential_dp(x).value
            end
            tol(a,b)=max(1e-7,1e-9*max(abs(a),abs(b)))
            bound=get(row,"best_upper_bound",nothing)
            bounds_ok=exact ? (r.lower_bound==value && value<=r.upper_bound &&
                (row["status"]!="OPTIMAL" || r.upper_bound==value)) :
                (bound===nothing ? row["status"]!="OPTIMAL" :
                 Float64(value)-bound<=tol(Float64(value),bound))
            if reference!==nothing
                row["reference_exact"]=string(reference)
                row["exact_reference_agreement"]=reference==value
                if exact
                    bounds_ok &= value<=reference<=r.upper_bound
                else
                    bounds_ok &= value<=reference
                    if bound!==nothing
                        q=Float64(reference)
                        bounds_ok &= q-bound<=tol(q,bound)
                    end
                end
            end
            reference_mismatch=reference!==nothing && value!=reference && row["status"]=="OPTIMAL"
            row["validation_scope"]=reference!==nothing ? "PHYSICAL_POLICY_AND_EXACT_REFERENCE" :
                exact ? "PHYSICAL_POLICY_AND_EXACT_CIR_BOUNDS" : "PHYSICAL_POLICY_AND_NATIVE_MILP_CERTIFICATE"
            row["consistent_bounds"]=bounds_ok
            policy_path=joinpath(folder,"policy.toml")
            save_policy(policy_path,r.policy)
            row["policy_file"]="policy.toml"
            row["policy_sha256"]=bytes2hex(sha256(read(policy_path)))
            row["policy_value_exact"]=string(value)
            row["best_feasible_objective"]=Float64(value)
            row["objective_policy_consistent"]=agrees
            row["feasibility_status"]="FEASIBLE_EXACT_POLICY"
            row["validation_seconds"]=(time_ns()-validation)/1e9
            row["certified_optimal"]=row["status"]=="OPTIMAL" && agrees && bounds_ok && !reference_mismatch
            if !agrees || !bounds_ok || reference_mismatch
                row["status"]="ERROR"
                row["termination_reason"]=!agrees ? "OBJECTIVE_POLICY_MISMATCH" :
                    reference_mismatch ? "EXACT_REFERENCE_MISMATCH" : "INCONSISTENT_BOUND"
            end
        else
            row["validation_scope"]="NO_RECOVERED_POLICY"
            if row["status"]=="OPTIMAL"
                row["status"]="ERROR"
                row["termination_reason"]="MISSING_OPTIMAL_POLICY"
            end
        end
    catch err
        row["status"]=err isa OutOfMemoryError ? "OUT_OF_MEMORY" : "ERROR"
        row["termination_reason"]=row["status"]
        row["certified_optimal"]=false
        row["error"]=sprint(showerror,err,catch_backtrace())
    end
    row["self_high_water_bytes"]=Sys.maxrss()
    atomic_toml(joinpath(folder,"result.toml"),row)
end

if abspath(PROGRAM_FILE)==@__FILE__
    length(ARGS) in (7,8) || error("worker.jl INSTANCE SHA256 PROBLEM METHOD SECONDS ATTEMPT_DIR SOLVER_CONFIG [EXACT_REFERENCE]")
    worker(ARGS)
end
