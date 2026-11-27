# Dedicated process: one planned job, fresh solver and cache. Not included by
# infrastructure tests. No top-level experiments from Phase 4 are imported.
using DecisionProgrammingAlgorithms, TOML, SHA, JuMP, LinearAlgebra
import MathOptInterface as MOI
import CPLEX

function atomic_toml(path, value)
    temp = path * ".tmp"
    open(io -> TOML.print(io, value; sorted=true), temp, "w")
    mv(temp, path; force=true)
end

function putfinite!(row, key, value)
    value === nothing && return
    value isa AbstractFloat && !isfinite(value) && return
    row[key] = value isa Symbol || value isa MOI.TerminationStatusCode || value isa MOI.ResultStatusCode ? string(value) : value
end

function configured_optimizer(file, name, seconds)
    config = TOML.parsefile(file)
    parameters = merge(config["common"], config[name])
    parameters["CPXPARAM_Threads"] == 1 || error("CPLEX thread limit must be one")
    parameters["CPXPARAM_TimeLimit"] = Float64(seconds)
    optimizer_with_attributes(CPLEX.Optimizer, collect(pairs(parameters))...), parameters
end

function solve_existing(algorithm, x, name, seconds, config)
    algorithm == "irbb" && return solve_probing(x)
    factory, _ = configured_optimizer(config, name, seconds)
    solve_paper_rdp(x; version=Symbol(algorithm), optimizer=factory, time_limit=seconds)
end

function warm_existing(algorithm, m, name, config)
    # Type/arity compilation on cheap synthetic input, never the measured input.
    # Runs only inside an explicitly launched run/resume command.
    sizes = algorithm == "irbb" ? (1:m) : unique([1,m])
    for k in sizes
        cheap = OilInstance([1.], ones(1,1), ones(k,1,1), [1.], ones(k))
        solve_existing(algorithm, cheap, name, 30., config)
    end
end

function policy_payload(p)
    Dict("test_mask" => string(p.tests),
         "drilling_rule" => [Dict("reports" => collect(k), "drill" => v)
                             for (k,v) in sort(collect(p.drill); by=first)])
end

function main()
    path, algorithm, name, seconds0, folder, config, warm, atol0, rtol0 = ARGS
    seconds = parse(Float64, seconds0)
    atol, rtol = parse(Float64, atol0), parse(Float64, rtol0)
    Threads.nthreads() == 1 || error("Julia thread limit must be one")
    BLAS.set_num_threads(1)
    for key in ("JULIA_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
        get(ENV,key,"") == "1" || error("thread environment mismatch: $key")
    end
    row = Dict{String,Any}("status" => "ERROR", "certified_optimal" => false,
        "feasibility_status" => "UNAVAILABLE", "julia_version" => string(VERSION),
        "julia_threads" => Threads.nthreads(), "blas_threads" => BLAS.get_num_threads(),
        "computation_threads" => 1,
        "thread_environment" => Dict(k => ENV[k] for k in
            ("JULIA_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")))
    try
        init = time_ns()
        x = load_oil(path)
        row["instance_hash"] = instance_hash(x)
        row["instance_file_sha256"] = bytes2hex(sha256(read(path)))
        algorithm in ("original", "corrected", "irbb") || error("unsupported algorithm")
        algorithm != "irbb" && prepare_paper_models!()
        started_warm = time_ns()
        warm == "true" && warm_existing(algorithm, ntests(x), name, config)
        row["warmup_seconds"] = (time_ns() - started_warm)/1e9
        row["initialization_seconds_after_imports"] = (time_ns() - init)/1e9
        if algorithm != "irbb"
            _, parameters = configured_optimizer(config, name, seconds)
            row["cplex_parameters"] = parameters
            row["optimization_threads"] = 1
            row["cplex_jl_version"] = string(pkgversion(CPLEX))
        end
        GC.gc()
        # The parent watchdog includes the entire solve, including preparation.
        # Julia time_ns and Python monotonic both use Linux CLOCK_MONOTONIC.
        marker = Dict("monotonic_seconds" => time_ns()/1e9, "unix_seconds" => time())
        atomic_toml(joinpath(folder,"started.toml"), marker)
        timed = @timed solve_existing(algorithm, x, name, seconds, config)
        r = timed.value
        row["elapsed"] = timed.time
        row["allocated_bytes"] = timed.bytes
        row["gc_seconds"] = timed.gctime
        row["compilation_seconds"] = timed.compile_time
        row["recompilation_seconds"] = timed.recompile_time
        row["self_high_water_bytes"] = Sys.maxrss()
        row["termination_reason"] = string(r.status)
        row["optimality_status"] = string(r.status)
        if algorithm == "irbb"
            row["status"] = r.status == :optimal_exact ? "OPTIMAL" : uppercase(string(r.status))
            row["bound_scope"] = "physical_exact_rational"
            row["best_feasible_objective"] = Float64(r.lower_bound)
            row["best_upper_bound"] = Float64(r.upper_bound)
            row["objective_exact"] = string(r.value)
            row["feasibility_status"] = "FEASIBLE_EXACT"
            row["tau_p"] = timed.time
            for (key, value) in (("irbb_nodes",r.stats.visited), ("pruned_nodes",r.stats.pruned),
                                  ("expanded_nodes",r.stats.expanded), ("oracle_evaluations",r.stats.evaluations),
                                  ("cache_misses",r.stats.evaluations), ("cache_hits",r.stats.cache_hits),
                                  ("evaluation_seconds",r.stats.evaluation_time), ("bound_seconds",r.stats.bound_time))
                putfinite!(row,key,value)
            end
        else
            row["status"] = r.status == MOI.OPTIMAL ? "OPTIMAL" : r.status == MOI.TIME_LIMIT ? "TIME_LIMIT" : string(r.status)
            row["bound_scope"] = algorithm == "original" ? "defective_source_model_nominal" : "physical_float64_model"
            row["solver_primal_status"] = string(r.primal_status)
            row["feasibility_status"] = algorithm == "original" ? "NOMINAL_"*string(r.primal_status) : "POLICY_UNVALIDATED"
            for (key, value) in (("nominal_objective",r.nominal_value),
                    ("nominal_lower_bound",r.nominal_lower_bound), ("nominal_upper_bound",r.nominal_upper_bound),
                    ("preprocessing_seconds",r.preprocessing_time), ("construction_seconds",r.build_time),
                    ("optimizer_attachment_seconds",r.attach_time), ("solver_seconds",r.solve_time),
                    ("variables",r.variables), ("constraints",r.constraints), ("milp_nodes",r.nodes),
                    ("shift",r.shift), ("policy_decoding_seconds",r.policy_decoding_time),
                    ("source_total_seconds_overlapping",r.source_total_time),
                    ("solver",r.solver), ("solver_version",r.solver_version), ("raw_status",r.raw_status))
                putfinite!(row,key,value)
            end
            if haskey(row,"solver_seconds")
                # Disjoint accounting: tau_p is the non-solver remainder of the
                # measured total, including layout, construction and extraction.
                row["tau_s"] = row["solver_seconds"]
                row["tau_p"] = timed.time - row["tau_s"]
            end
            if algorithm == "corrected"
                putfinite!(row,"best_upper_bound",r.nominal_upper_bound)
            end
            for k in (:raw_invalid_test_rows, :raw_invalid_drilling_rows, :missing_reachable_rows, :invalid_reachable_rows)
                putfinite!(row,string(k),getproperty(r.policy_diagnostics,k))
            end
            if haskey(row,"nominal_lower_bound") && haskey(row,"nominal_upper_bound")
                gap = max(0.,row["nominal_upper_bound"]-row["nominal_lower_bound"])
                row["nominal_relative_gap"] = gap/max(1.,abs(row["nominal_lower_bound"]))
            end
        end
        # Persist the solve before independent validation, whose time is separate.
        atomic_toml(joinpath(folder,"solved.toml"), row)
        if r.policy !== nothing
            started_validation = time_ns()
            v = evaluate_policy(x,r.policy)
            row["validation_seconds"] = (time_ns()-started_validation)/1e9
            row["policy"] = policy_payload(r.policy)
            row["policy_value_exact"] = string(v)
            row["policy_value"] = Float64(v)
            row["policy_complete"] = true
            row["best_feasible_objective"] = Float64(v)
            row["feasibility_status"] = "FEASIBLE_EXACT_POLICY"
            objective = algorithm == "irbb" ? Float64(r.value) : r.nominal_value
            consistent = objective !== nothing && abs(objective-Float64(v)) <= max(atol,rtol*max(abs(objective),abs(Float64(v))))
            row["objective_policy_consistent"] = consistent
            row["certified_optimal"] = algorithm != "original" && row["status"] == "OPTIMAL" && consistent
            if algorithm == "corrected" && !consistent
                row["status"] = "ERROR"
                row["termination_reason"] = "OBJECTIVE_POLICY_MISMATCH"
            end
        else
            row["policy_complete"] = false
            algorithm == "corrected" && (row["feasibility_status"] = "POLICY_UNAVAILABLE")
            if algorithm == "corrected" && row["status"] == "OPTIMAL"
                row["status"] = "ERROR"
                row["termination_reason"] = "INVALID_RECOVERED_POLICY"
            end
        end
    catch e
        row["status"] = e isa OutOfMemoryError ? "OUT_OF_MEMORY" : "ERROR"
        row["termination_reason"] = row["status"]
        row["error"] = sprint(showerror,e,catch_backtrace())
        row["certified_optimal"] = false
    end
    row["self_high_water_bytes"] = Sys.maxrss()
    atomic_toml(joinpath(folder,"result.toml"),row)
end

main()
