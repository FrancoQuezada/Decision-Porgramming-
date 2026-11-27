# This entrypoint never imports the optimization package. Only run/resume can
# launch workers; plan/status/prepare/summarize are safe inspection commands.
root = normpath(joinpath(@__DIR__,"..","..","..",".."))
python = get(ENV, "DP_BENCHMARK_PYTHON", "python3")
script = joinpath(@__DIR__,"benchmark.py")
julia = joinpath(Sys.BINDIR, Base.julia_exename())
cmd = addenv(`$python $script $ARGS`, "DP_BENCHMARK_JULIA" => julia)
process = run(ignorestatus(cmd))
exit(process.exitcode)
