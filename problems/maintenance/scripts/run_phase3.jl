include("Phase3Experiments.jl")
root=normpath(joinpath(@__DIR__,"..","..",".."))
configpath=isempty(ARGS) ? joinpath(root,"experiments","configurations","phase3.toml") : abspath(ARGS[1])
Phase3Experiments.run(root,configpath)
