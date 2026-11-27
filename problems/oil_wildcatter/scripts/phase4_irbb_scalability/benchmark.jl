# Campaign entrypoint, input generation and a narrow adapter to the existing worker.
using TOML
const ROOT = normpath(joinpath(@__DIR__,"..","..","..",".."))
const CONFIG = joinpath(ROOT, "experiments", "phase4_irbb_scalability", "config.toml")
mode = isempty(ARGS) ? "" : popfirst!(ARGS)

if mode in ("--generate", "--worker")
    using DecisionProgrammingAlgorithms
end

if mode == "--generate"
    config = TOML.parsefile(CONFIG)
    base = TOML.parsefile(joinpath(ROOT, config["base_config"]))
    base["experiments"]["informative_profile"] == "standard" || error("Expected the existing standard profile")
    dest = joinpath(ROOT, config["input_directory"])
    mkpath(joinpath(dest, "instances"))
    records = Dict{String,Any}[]
    for m in config["sizes"], (j, seed) in enumerate(base["experiments"]["informative_seeds"])
        id = "B_standard_m$(m)_s$(seed)"
        path = joinpath(dest, "instances", id * ".toml")
        # Same call as the standard profile in problems/oil_wildcatter/scripts/phase4/generate.jl.
        # A resumed preparation retains already serialized inputs.
        x = if isfile(path)
            load_oil(path)
        else
            generated = generate_oil(m, seed; accuracy=.8)
            save_oil(path, generated)
            generated
        end
        informative = all(length(unique(eachrow(x.geology * x.reports[i,:,:]))) > 1 for i in 1:m)
        push!(records, Dict("id" => id, "campaign" => "B", "profile" => "standard",
            "seed" => seed, "seed_index" => j, "tests" => m,
            "states" => size(x.geology, 2), "reports" => size(x.reports, 3),
            "instance_hash" => instance_hash(x), "instance" => relpath(path, ROOT),
            "statistically_informative" => informative))
    end
    write_records(joinpath(dest, "cases.csv"), records)
elseif mode == "--worker"
    const MAX_TESTS = maximum(TOML.parsefile(CONFIG)["sizes"])
    # More-specific Julia dispatch changes only the artificial size guard.
    # The included worker retains its original measurement and policy handling.
    function solve_existing(algorithm::String, x::OilInstance, name, seconds, config)
        algorithm == "irbb" || error("This campaign runs only IRBB")
        solve_probing(x; max_tests=MAX_TESTS)
    end
    include(joinpath(@__DIR__,"..","phase4_extended","worker.jl"))
elseif isempty(mode)
    python = get(ENV, "DP_BENCHMARK_PYTHON", "python3")
    script = joinpath(@__DIR__,"benchmark.py")
    julia = joinpath(Sys.BINDIR, Base.julia_exename())
    process = run(ignorestatus(addenv(`$python $script`, "DP_BENCHMARK_JULIA" => julia)))
    exit(process.exitcode)
else
    error("Launch without arguments: julia --project=. problems/oil_wildcatter/scripts/phase4_irbb_scalability/benchmark.jl")
end
