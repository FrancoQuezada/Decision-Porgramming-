# Reuse the existing bound-free CIR worker and its atomic saves/validation.
include(joinpath(@__DIR__,"..","sequential_cir_benchmark","worker.jl"))
if abspath(PROGRAM_FILE)==@__FILE__
    length(ARGS)==1 || error("worker.jl ATTEMPT_DIRECTORY")
    worker(abspath(only(ARGS)))
end
